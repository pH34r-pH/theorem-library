"""Synthetic tests of source observation identities and attribution."""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from source_evidence import fingerprint, validate_pilot


H = "a" * 64
COMMIT = "b" * 40


def observation(subject, origin, status, reason, evidence):
    pin = fingerprint(subject)
    return {"subject": subject, "observedOn": "2026-12-01",
            "review": {"inputSha256": pin, "finding": "synthetic review", "openQuestions": ["pending"]},
            "checks": [{"origin": origin, "scope": "synthetic check", "status": status,
                        "reason": reason, "inputSha256": pin, "evidence": evidence}],
            "understanding": "unassessed", "supersedes": None}


def formal(family, name):
    files = {f"lean/docs/{family}.md": H, "lean/lean-toolchain": H, "lean/lake-manifest.json": H,
             f"lean/ComparatorChallenges/{name}.lean": H, f"lean/ComparatorChallenges/{name}.json": H}
    source = {"kind": "formal-statement", "repository": "openai/math", "revision": COMMIT,
              "declaration": f"OAI.{name}", "family": family, "challenge": name,
              "solutionModule": "Synthetic", "lines": [1, 2], "rangeSha256": H,
              "files": files, "toolchain": "synthetic", "mathlib": COMMIT}
    subject = {"id": f"openai/math:OAI.{name}", "origin": "external", "domain": "synthetic domain",
               "hypotheses": ["synthetic premise"], "definitions": ["synthetic definition"], "source": source}
    slug = {382: "schanuel", 383: "abc", 384: "erh"}[family]
    evidence = {"report": f"https://math.mit.edu/~drew/{slug}/", "reportSha256": H,
                "checker": "synthetic checker", "checkerVersion": "1", "revision": COMMIT,
                "inputs": {"logs/challenge-files.sha256": H, f"logs/{name}.comparator.json": H,
                           f"logs/{name}.judge.log": H}, "statementSha256": H}
    row = observation(subject, "independent-checker", "passed", "completed", evidence)
    row["checks"].append({"origin": "not-run", "scope": "local replay", "status": "not-run",
                          "reason": "not-requested", "inputSha256": fingerprint(subject), "evidence": None})
    return row


def fixture():
    local = {"id": "FRM-000020", "origin": "local", "domain": "synthetic domain",
             "hypotheses": ["synthetic premise"], "definitions": ["synthetic definition"],
             "source": {"kind": "local-control", "revision": COMMIT, "declaration": "Synthetic.control",
                        "environmentSha256": H, "comparisonSha256": H}}
    local_row = observation(local, "project-ci", "passed", "completed",
                            {"revision": COMMIT, "run": 1, "job": 2,
                             "workflow": ".github/workflows/lean.yml"})
    bundle = {"id": "alpo.ge:statements_only/Synthetic.lean", "origin": "external",
              "domain": "synthetic domain", "hypotheses": ["synthetic premise"],
              "definitions": ["synthetic definition"],
              "source": {"kind": "statement-only", "url": "https://alpo.ge/statements_only.tar.gz",
                         "archiveSha256": H, "member": "statements_only/Synthetic.lean", "memberSha256": H}}
    bundle_row = observation(bundle, "not-run", "not-run", "skipped", None)
    rows = [local_row, formal(382, "Alpha"), formal(383, "Beta"), formal(384, "Gamma"), bundle_row]
    relation = {"id": "synthetic-relation", "kind": "analogy",
                "from": {"id": rows[0]["subject"]["id"], "inputSha256": fingerprint(rows[0]["subject"])},
                "to": {"id": rows[1]["subject"]["id"], "inputSha256": fingerprint(rows[1]["subject"])},
                "justification": "synthetic comparison", "mapping": None, "citation": None,
                "declarationEvidence": None}
    return {"schemaVersion": 1, "observations": rows, "relations": [relation]}


class SourceEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.pilot = fixture()
        self.results = {"FRM-000020": {}}
        self.local = patch("source_evidence._local_control")
        self.local.start()
        self.addCleanup(self.local.stop)

    def check(self, previous=None):
        return validate_pilot(Path("."), self.pilot, self.results, previous)

    def test_attribution_and_unperformed_are_separate(self):
        report = self.check()
        self.assertEqual(len(report["observations"]), 5)
        self.assertEqual(report["kernelReplay"], "not-run")
        self.assertEqual(report["empiricalApplicability"], "unmeasured")
        local = report["observations"]["FRM-000020"]
        external = report["observations"]["openai/math:OAI.Alpha"]
        unperformed = report["observations"]["alpo.ge:statements_only/Synthetic.lean"]
        self.assertEqual(len(local["projectChecks"]), 1)
        self.assertEqual(local["attributedChecks"], [])
        self.assertEqual(len(external["attributedChecks"]), 1)
        self.assertEqual(external["projectChecks"], [])
        self.assertEqual(external["publicInventory"], "excluded")
        self.assertEqual(unperformed["unperformedChecks"][0]["status"], "not-run")
        self.assertEqual(set(self.results), {"FRM-000020"})

    def test_independent_report_cannot_be_relabelled_as_project_ci(self):
        row = self.pilot["observations"][1]
        check = row["checks"][0]
        check.update(origin="project-ci", evidence=self.pilot["observations"][0]["checks"][0]["evidence"])
        with self.assertRaisesRegex(ValueError, "only the local control"):
            self.check()

    def test_identical_check_cannot_supersede_a_timeout_with_a_pass(self):
        original = self.pilot["observations"][1]
        original["checks"][0].update(status="incomplete", reason="timeout")
        previous = deepcopy(self.pilot)
        successor = deepcopy(original)
        successor["supersedes"] = fingerprint(original)
        successor["checks"][0].update(status="passed", reason="completed")
        self.pilot["observations"].append(successor)
        with self.assertRaisesRegex(ValueError, "same check"):
            self.check(previous)
        successor["checks"][0]["evidence"]["reportSha256"] = "c" * 64
        verified = self.check(previous)
        self.assertEqual(verified["observations"][original["subject"]["id"]]["priorObservationSha256"],
                         [fingerprint(original)])

    def test_nonpass_outcomes_are_preserved(self):
        for status, reason in (("failed", "checker-rejection"), ("incomplete", "timeout"),
                               ("not-run", "skipped")):
            with self.subTest(status=status):
                row = self.pilot["observations"][1]
                row["checks"][0].update(status=status, reason=reason)
                report = self.check()
                check = report["observations"][row["subject"]["id"]]["attributedChecks"][0]
                self.assertEqual((check["status"], check["reason"]), (status, reason))

    def test_contradictory_status_reason_rejected(self):
        for reason in ("checker-rejection", "timeout", "skipped"):
            with self.subTest(reason=reason):
                self.pilot["observations"][1]["checks"][0].update(status="passed", reason=reason)
                with self.assertRaises(ValueError):
                    self.check()

    def test_subject_changes_require_new_review_and_check_pins(self):
        for field in ("domain", "hypotheses", "definitions", "revision", "rangeSha256", "toolchain"):
            with self.subTest(field=field):
                self.pilot = fixture()
                subject = self.pilot["observations"][1]["subject"]
                if field in ("domain", "hypotheses", "definitions"):
                    subject[field] = "changed" if field == "domain" else ["changed"]
                else:
                    subject["source"][field] = "c" * (40 if field == "revision" else 64) if field != "toolchain" else "changed"
                with self.assertRaises(ValueError):
                    self.check()

    def test_malformed_evidence_pins_rejected(self):
        for field in ("reportSha256", "statementSha256"):
            with self.subTest(field=field):
                self.pilot = fixture()
                self.pilot["observations"][1]["checks"][0]["evidence"][field] = "not-a-digest"
                with self.assertRaises(ValueError):
                    self.check()

    def test_previous_relations_cannot_be_edited_in_place_or_silently_replaced(self):
        previous = deepcopy(self.pilot)
        self.pilot["relations"][0]["id"] = "different-name"
        with self.assertRaisesRegex(ValueError, "preserve previous source relations"):
            self.check(previous)
        self.pilot = deepcopy(previous)
        prior = self.pilot["relations"][0]
        successor = {**prior, "justification": "New inspection.", "supersedes": fingerprint(prior)}
        self.pilot["relations"].append(successor)
        relation, = self.check(previous)["relations"]
        self.assertEqual(relation["priorRelationSha256"], [fingerprint(prior)])
        self.assertEqual(relation["relationSha256"], fingerprint(successor))
        successor["supersedes"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "relation supersession"):
            self.check(previous)

    def test_only_affected_relations_need_refreshed_pins(self):
        previous = deepcopy(self.pilot)
        original = self.pilot["observations"][1]
        new = deepcopy(original)
        new["supersedes"] = fingerprint(original)
        new["subject"]["definitions"] = ["updated definition"]
        new_pin = fingerprint(new["subject"])
        for entry in [new["review"], *new["checks"]]:
            entry["inputSha256"] = new_pin
        self.pilot["observations"].append(new)
        with self.assertRaisesRegex(ValueError, "stale input pin"):
            self.check(previous)
        old = self.pilot["relations"][0]
        self.pilot["relations"].append({**old, "supersedes": fingerprint(old),
                                         "to": {**old["to"], "inputSha256": new_pin}})
        updated = self.check(previous)
        self.assertEqual(updated["relations"][0]["to"]["inputSha256"], new_pin)
        other = updated["observations"][self.pilot["observations"][2]["subject"]["id"]]
        self.assertEqual(other["priorObservationSha256"], [])

    def test_appended_history_and_prefix(self):
        previous = deepcopy(self.pilot)
        original = self.pilot["observations"][2]
        successor = deepcopy(original)
        successor["observedOn"] = "2026-12-02"
        successor["supersedes"] = fingerprint(original)
        self.pilot["observations"].append(successor)
        report = self.check(previous)
        entry = report["observations"][original["subject"]["id"]]
        self.assertEqual(entry["priorObservationSha256"], [fingerprint(original)])
        self.assertEqual(entry["observationSha256"], fingerprint(successor))
        self.assertEqual(self.pilot["observations"][:-1], previous["observations"])
        successor["supersedes"] = "0" * 64
        with self.assertRaises(ValueError):
            self.check(previous)
        self.pilot = deepcopy(previous)
        self.pilot["observations"].pop()
        with self.assertRaises(ValueError):
            self.check(previous)


if __name__ == "__main__":
    unittest.main()
