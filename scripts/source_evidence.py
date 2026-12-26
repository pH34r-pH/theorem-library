"""Check bounded source observations without importing or running external Lean code."""

import hashlib
import json
import re
from datetime import date

from evidence_relations import validate_relations
from validate_applicability import _git_blob, require


def fingerprint(item):
    raw = json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def _fields(record, names, label):
    require(isinstance(record, dict) and set(record) == set(names.split()), f"invalid {label} fields")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _texts(values):
    return (isinstance(values, list) and bool(values) and all(map(_text, values))
            and len(set(values)) == len(values))


def _hex(value, size=64):
    return isinstance(value, str) and re.fullmatch(f"[0-9a-f]{{{size}}}", value)


def _git_statement(subject, source):
    _fields(source, "kind repository revision declaration family challenge solutionModule lines "
            "rangeSha256 files toolchain mathlib", "formal statement")
    declaration = source["declaration"]
    challenge = source["challenge"]
    require(source["repository"] == "openai/math" and _hex(source["revision"], 40)
            and _text(declaration) and declaration.startswith("OAI.")
            and subject["id"] == f"openai/math:{declaration}"
            and type(source["family"]) is int and source["family"] in {382, 383, 384}
            and re.fullmatch("[A-Za-z]+", challenge), "expected a source-qualified external statement")
    files = source["files"]
    expected = {f"lean/docs/{source['family']}.md", "lean/lean-toolchain", "lean/lake-manifest.json",
                f"lean/ComparatorChallenges/{challenge}.lean", f"lean/ComparatorChallenges/{challenge}.json"}
    require(isinstance(files, dict) and set(files) == expected and all(_hex(pin) for pin in files.values())
            and _hex(source["rangeSha256"]) and _hex(source["mathlib"], 40)
            and _text(source["toolchain"]) and _text(source["solutionModule"]),
            "incomplete statement, scope or environment identity")
    lines = source["lines"]
    require(isinstance(lines, list) and len(lines) == 2 and all(type(n) is int for n in lines)
            and 0 < lines[0] <= lines[1], "invalid inspected statement range")


def _statement_bundle(subject, source):
    _fields(source, "kind url archiveSha256 member memberSha256", "statement bundle")
    require(source["url"] == "https://alpo.ge/statements_only.tar.gz"
            and re.fullmatch(r"statements_only/[A-Za-z0-9_]+\.lean", source["member"])
            and subject["id"] == "alpo.ge:" + source["member"]
            and _hex(source["archiveSha256"]) and _hex(source["memberSha256"]),
            "expected an exact statement bundle and member")


def _local_control(root, subject, source, current):
    _fields(source, "kind revision declaration environmentSha256 comparisonSha256", "local control")
    require(subject["id"] == "FRM-000020" and _hex(source["revision"], 40)
            and _hex(source["environmentSha256"]) and _hex(source["comparisonSha256"]),
            "expected the existing control identity")
    if current is None:
        return
    proof = current["declarations"][0]
    scope = current["formalScope"]
    require(subject["domain"] == scope["domain"] and subject["hypotheses"] == scope["premises"]
            and subject["definitions"] == [scope["map"]], "control does not match applicability record")
    require(source["declaration"] == proof["declaration"]
            and source["environmentSha256"] == current["formalEnvironmentSha256"]
            and source["comparisonSha256"] == current["sourceComparison"]["inputSha256"],
            "local control comparison is stale")
    for path, expected in current["proofSource"]["sha256"].items():
        require(hashlib.sha256(_git_blob(root, source["revision"], path)).hexdigest() == expected,
                "project check covered different proof sources")
    record = json.loads(_git_blob(root, source["revision"], "docs/source-correspondence.json"))
    check = record["comparisons"][subject["id"]]
    require(check == current["sourceComparison"], "project check covered a different source comparison")


def _check_outcome(check):
    allowed = {
        "passed": {"completed"},
        "failed": {"counterexample", "checker-rejection", "execution-failure"},
        "incomplete": {"timeout", "resource-limit", "interrupted", "missing-artifact"},
        "not-run": {"not-requested", "missing-artifact", "skipped", "unavailable"},
    }
    require(check["reason"] in allowed.get(check["status"], set()), "check status contradicts reason")
    require(_text(check["scope"]), "missing check scope")


def _external_report(source, check):
    data = check["evidence"]
    _fields(data, "report reportSha256 checker checkerVersion revision inputs statementSha256", "checker report")
    report = {382: "schanuel", 383: "abc", 384: "erh"}[source["family"]]
    expected = f"https://math.mit.edu/~drew/{report}/"
    name = source["challenge"]
    required = {"logs/challenge-files.sha256", f"logs/{name}.comparator.json", f"logs/{name}.judge.log"}
    require(data["report"] == expected and _hex(data["reportSha256"]) and _text(data["checker"])
            and _text(data["checkerVersion"]) and data["revision"] == source["revision"]
            and data["statementSha256"] == source["files"][f"lean/ComparatorChallenges/{name}.lean"]
            and set(data["inputs"]) == required and all(_hex(pin) for pin in data["inputs"].values()),
            "checker report does not cover the inspected statement")


def _check(subject, pin, check):
    _fields(check, "origin scope status reason inputSha256 evidence", "check")
    require(check["inputSha256"] == pin, "check association is stale")
    _check_outcome(check)
    source = subject["source"]
    if check["origin"] == "project-ci":
        data = check["evidence"]
        _fields(data, "revision run job workflow", "project run")
        require(subject["origin"] == "local" and data["revision"] == source["revision"]
                and data["workflow"] == ".github/workflows/lean.yml"
                and all(type(data[key]) is int and data[key] > 0 for key in ("run", "job")),
                "only the local control can cite project CI")
    elif check["origin"] == "independent-checker":
        require(source["kind"] == "formal-statement", "checker lacks a formal statement")
        _external_report(source, check)
    else:
        require(check["origin"] == "not-run" and check["status"] == "not-run"
                and check["evidence"] is None, "unattributed check cannot establish a result")


def _observation(root, row, current):
    _fields(row, "subject observedOn review checks understanding supersedes", "source observation")
    subject = row["subject"]
    _fields(subject, "id origin domain hypotheses definitions source", "source subject")
    require(_text(subject["id"]) and _text(subject["domain"]) and _texts(subject["hypotheses"]) and _texts(subject["definitions"]),
            "incomplete statement context")
    require(date.fromisoformat(row["observedOn"]).isoformat() == row["observedOn"],
            "invalid observation date")
    source = subject["source"]
    if subject["origin"] == "local":
        require(source["kind"] == "local-control", "invalid local control")
        _local_control(root, subject, source, current)
    else:
        require(subject["origin"] == "external", "unattributed source")
        if source["kind"] == "formal-statement":
            _git_statement(subject, source)
        else:
            require(source["kind"] == "statement-only", "invalid source kind")
            _statement_bundle(subject, source)
    pin = fingerprint(subject)
    review = row["review"]
    _fields(review, "inputSha256 finding openQuestions", "scope review")
    require(review["inputSha256"] == pin and _text(review["finding"]) and _texts(review["openQuestions"]),
            "missing or stale source review")
    require(row["understanding"] in {"unassessed", "outline-only"}, "unsupported explanation state")
    checks = row["checks"]
    require(isinstance(checks, list) and checks and len({c["scope"] for c in checks}) == len(checks),
            "missing or duplicate check scope")
    for check in checks:
        _check(subject, pin, check)
    origins = {check["origin"] for check in checks}
    expected = {"local-control": {"project-ci"}, "statement-only": {"not-run"},
                "formal-statement": {"independent-checker", "not-run"}}
    require(origins == expected[source["kind"]], "missing source, checker or local replay disclosure")
    return pin


def _report_entry(row, pin, history):
    """Never infer a kernel check on this machine, empirical support or export status."""
    subject = row["subject"]
    local = subject["origin"] == "local"
    return {
        "origin": subject["origin"], "inputSha256": pin, "observedOn": row["observedOn"],
        "inspected": subject["source"], "domain": subject["domain"],
        "hypotheses": subject["hypotheses"], "definitions": subject["definitions"],
        "projectChecks": [item for item in row["checks"] if item["origin"] == "project-ci"],
        "attributedChecks": [item for item in row["checks"] if item["origin"] == "independent-checker"],
        "checkAuthority": "references-only",
        "unperformedChecks": [item for item in row["checks"] if item["origin"] == "not-run"],
        "review": row["review"], "understanding": row["understanding"],
        "publicInventory": "existing-control" if local else "excluded",
        "observationSha256": history[-1], "priorObservationSha256": history[:-1],
    }


def _history(rows):
    require(isinstance(rows, list) and rows, "missing source observations")
    latest, pins = {}, {}
    for row in rows:
        identifier = row["subject"]["id"]
        prior = latest.get(identifier)
        history = pins.setdefault(identifier, [])
        require(row["supersedes"] == (history[-1] if history else None), "missing supersession reference")
        if prior:
            require(prior["observedOn"] <= row["observedOn"], "source history went backwards")
        history.append(fingerprint(row))
        latest[identifier] = row
    return latest, pins


def _record_outcomes(row, outcomes):
    """A new observation cannot rewrite a result for the same evidence and scope."""
    for check in row["checks"]:
        if check["origin"] == "not-run":
            continue
        data = check["evidence"]
        identity = (data["run"], data["job"]) if check["origin"] == "project-ci" else data["reportSha256"]
        key = (row["subject"]["id"], check["origin"], identity, check["scope"])
        result = (check["status"], check["reason"])
        require(outcomes.setdefault(key, result) == result, "conflicting outcomes for the same check")


def preserve_history(pilot, previous):
    for field in ("observations", "relations"):
        prefix = previous[field]
        require(isinstance(prefix, list) and isinstance(pilot[field], list)
                and pilot[field][:len(prefix)] == prefix, f"preserve previous source {field} before superseding")


def _relation_history(rows, archived, subjects):
    require(isinstance(rows, list) and rows, "missing scoped source relationship")
    latest, history = {}, {}
    for row in rows:
        identifier = row["id"]
        prior = history.setdefault(identifier, [])
        relation = dict(row)
        require(relation.pop("supersedes", None) == (prior[-1] if prior else None),
                "incorrect relation supersession reference")
        if prior:
            old = latest[identifier]
            require(old["kind"] == relation["kind"] and all(
                old[side]["id"] == relation[side]["id"] for side in ("from", "to")
            ), "new relation type or endpoints require their own identity")
        endpoints = {}
        for side in ("from", "to"):
            ref = relation[side]
            key = ref["id"], ref["inputSha256"]
            require(key in archived, "unknown or stale input pin in relation history")
            endpoints[ref["id"]] = archived[key]
        validate_relations([relation], endpoints)
        prior.append(fingerprint(row))
        latest[identifier] = relation
    summaries = validate_relations(list(latest.values()), subjects)
    for item in summaries:
        pins = history[item["id"]]
        item.update(relationSha256=pins[-1], priorRelationSha256=pins[:-1])
    return summaries


def _validate_pilot(root, pilot, results, previous):
    _fields(pilot, "schemaVersion observations relations", "source pilot")
    require(type(pilot["schemaVersion"]) is int and pilot["schemaVersion"] == 1, "unsupported evidence schema")
    rows = pilot["observations"]
    if previous is not None:
        preserve_history(pilot, previous)
    latest, history = _history(rows)
    subjects, report, outcomes, archived = {}, {}, {}, {}
    for row in rows:
        subject = row["subject"]
        identifier = subject["id"]
        active = latest[identifier] is row
        pin = _observation(root, row, results.get(identifier) if active else None)
        _record_outcomes(row, outcomes)
        scoped = {key: subject[key] for key in ("origin", "domain", "hypotheses", "definitions")}
        scoped["inputSha256"] = pin
        archived[identifier, pin] = scoped
        if active:
            subjects[identifier] = scoped
            report[identifier] = _report_entry(row, pin, history[identifier])
    kinds = [item["subject"]["source"] for item in latest.values()]
    families = {item["family"] for item in kinds if item["kind"] == "formal-statement"}
    require(len(kinds) == 5 and families == {382, 383, 384} and "FRM-000020" in results
            and "FRM-000020" in report and any(item["kind"] == "statement-only" for item in kinds),
            "expected one local control, three external families and one statement-only source")
    relations = _relation_history(pilot["relations"], archived, subjects)
    return {"schemaVersion": 1, "scope": "source-inspection", "sourceDocumentSha256": fingerprint(pilot),
            "objectVerification": "not-requested", "proofQualification": "outside-this-check",
            "kernelReplay": "not-run", "empiricalApplicability": "unmeasured",
            "observations": report, "relations": relations}


def validate_pilot(root, pilot, results, previous=None):
    try:
        return _validate_pilot(root, pilot, results, previous)
    except (AttributeError, IndexError, KeyError, TypeError) as exc:
        raise ValueError("malformed source evidence") from exc
