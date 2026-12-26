import unittest

from evidence_relations import validate_relations


def subject(digest, domain="shared domain", hypotheses=(), definitions=(), origin="external", **extra):
    return {"inputSha256": digest * 64, "domain": domain, "hypotheses": list(hypotheses),
            "definitions": list(definitions), "origin": origin, **extra}


def endpoint(identifier, value):
    return {"id": identifier, "inputSha256": value["inputSha256"]}


def base_row(identifier, kind, left, right, **extra):
    return {"id": identifier, "kind": kind, "from": endpoint("A", left), "to": endpoint("B", right),
            "justification": "Scoped synthetic relation only.", "mapping": None, "citation": None,
            "declarationEvidence": None, **extra}


class EvidenceRelationTests(unittest.TestCase):
    def setUp(self):
        self.a = subject("a")
        self.b = subject("b")
        self.subjects = {"A": self.a, "B": self.b}

    def test_noninferential_kinds_are_reported_without_mapping_or_promotion(self):
        rows = [base_row("R1", "shared-machinery", self.a, self.b),
                base_row("R2", "analogy", self.a, self.b),
                base_row("R3", "empirical-applicability", self.a, self.b, status="unmeasured")]
        results = validate_relations(rows, self.subjects)
        self.assertEqual([item["kind"] for item in results],
                         ["shared-machinery", "analogy", "empirical-applicability"])
        self.assertTrue(all(item["mapping"] is None for item in results))
        self.assertEqual(results[2]["status"], "unmeasured")

    def test_subject_ids_are_opaque(self):
        left, right = "FRM-000020", "openai/math:OAI.NumberTheory.ABC.abc"
        row = base_row("R12", "analogy", self.a, self.b)
        row["from"], row["to"] = endpoint(left, self.a), endpoint(right, self.b)
        result = validate_relations([row], {left: self.a, right: self.b})[0]
        self.assertEqual(result["to"]["id"], right)

    def test_cited_specialization_keeps_added_conditions_open(self):
        source = subject("c", "real vector space", ["x is nonzero"], ["normalize(x)"])
        target = subject("d", "finite real vector space", ["x is nonzero", "finite dimension"],
                         ["normalize(x)", "chosen basis"])
        citation = {"repository": "papers/example", "commit": "1" * 40, "path": "paper.md",
                    "recordId": "claim-2", "sha256": "2" * 64}
        mapping = {"domain": {"from": source["domain"], "to": target["domain"],
                              "openObligation": "Relate the finite-dimensional restriction."},
                   "hypotheses": [{"from": "x is nonzero", "to": "x is nonzero", "openObligation": None},
                                  {"from": None, "to": "finite dimension", "openObligation": "Account for the added premise."}],
                   "definitions": [{"from": "normalize(x)", "to": "normalize(x)", "openObligation": None},
                                   {"from": None, "to": "chosen basis", "openObligation": "Account for basis choice."}]}
        row = {"id": "R4", "kind": "specialization", "from": endpoint("A", source),
               "to": endpoint("B", target), "justification": "Cited specialization; extra scope remains open.",
               "mapping": mapping, "citation": citation, "declarationEvidence": None}
        result = validate_relations([row], {"A": source, "B": target})[0]
        self.assertEqual(len(result["openObligations"]), 3)
        self.assertEqual(result["citation"], citation)

    def test_scoped_specialization_needs_its_actual_domain_and_all_conditions(self):
        source = subject("c", "nonempty arrays", ["valid index"], ["first entry"])
        target = subject("d", "nonempty arrays", ["index zero"], ["first entry"])
        mapping = {"domain": {"from": source["domain"], "to": target["domain"], "openObligation": None},
                   "hypotheses": [{"from": "valid index", "to": "index zero", "openObligation": None}],
                   "definitions": [{"from": "first entry", "to": "first entry", "openObligation": None}]}
        citation = {"repository": "papers/example", "commit": "1" * 40, "path": "paper.md",
                    "recordId": "example-1", "sha256": "2" * 64}
        row = base_row("array-example", "specialization", source, target, mapping=mapping, citation=citation)
        subjects = {"A": source, "B": target}
        item, = validate_relations([row], subjects)
        self.assertEqual(item["openObligations"], [])
        self.assertEqual(item["qualification"], "reference-only")
        mapping["domain"]["to"] = "all arrays"
        with self.assertRaisesRegex(ValueError, "exact subject domains"):
            validate_relations([row], subjects)
        mapping["domain"]["to"] = target["domain"]
        mapping["hypotheses"] = []
        with self.assertRaisesRegex(ValueError, "omit or duplicate"):
            validate_relations([row], subjects)

    def test_unmapped_hypothesis_must_remain_an_open_obligation(self):
        source = subject("c", hypotheses=["H"])
        target = subject("d")
        row = base_row("R5", "paper-implication", source, target)
        row.update(citation={"repository": "papers/x", "commit": "1" * 40, "path": "x.md",
                             "recordId": "x", "sha256": "2" * 64})
        row["mapping"] = {"domain": {"from": source["domain"], "to": target["domain"], "openObligation": None},
                          "hypotheses": [{"from": "H", "to": None, "openObligation": None}],
                          "definitions": []}
        with self.assertRaisesRegex(ValueError, "unmapped hypotheses must remain open"):
            validate_relations([row], {"A": source, "B": target})

    def test_stale_endpoint_pin_and_analogy_promotion_are_rejected(self):
        row = base_row("R6", "analogy", self.a, self.b)
        row["to"]["inputSha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "stale input pin"):
            validate_relations([row], self.subjects)
        row = base_row("R7", "analogy", self.a, self.b)
        row["kind"] = "paper-implication"
        with self.assertRaisesRegex(ValueError, "exact source citation"):
            validate_relations([row], self.subjects)

    def test_independent_singleton_edges_do_not_compose_without_joint_evidence(self):
        # Two independent singletons {t} and {t²} cannot establish joint
        # independence. The combined pair satisfies Y - X² = 0.
        c = subject("c", hypotheses=["t is transcendental"], definitions=["{t, t²}"])
        subjects = {"A": self.a, "B": self.b, "C": c}
        first = base_row("R8", "shared-machinery", self.a, self.b)
        second = {**base_row("R9", "shared-machinery", self.b, c),
                  "from": endpoint("B", self.b), "to": endpoint("C", c)}
        first["justification"] = "The singleton {t} has its own statement."
        second["justification"] = "The singleton {t²} has its own statement."
        results = validate_relations([first, second], subjects)
        self.assertEqual([(item["from"]["id"], item["to"]["id"]) for item in results],
                         [("A", "B"), ("B", "C")])
        proposed = {**base_row("R10", "composition", self.a, c),
                    "to": endpoint("C", c), "justification": "Combine {t} and {t²} without joint evidence."}
        with self.assertRaisesRegex(ValueError, "unsupported relation kind"):
            validate_relations([first, second, proposed], subjects)

    def test_formal_dependency_requires_subject_bound_declaration_and_check(self):
        metadata = {"checkReference": "checks/result.json#dependency", "checkSha256": "3" * 64,
                    "sourceCommit": "4" * 40, "sourcePath": "TheoremLibrary/Example.lean",
                    "sourceSha256": "5" * 64, "module": "TheoremLibrary.Example",
                    "declaration": "TheoremLibrary.Example.usesBase"}
        local = subject("c", origin="local", declarationEvidence=metadata)
        target = subject("d", origin="local", declarationEvidence={**metadata, "declaration": "TheoremLibrary.Example.base"})
        subjects = {"A": local, "B": target}
        mapping = {"domain": {"from": local["domain"], "to": target["domain"], "openObligation": None},
                   "hypotheses": [], "definitions": []}
        evidence = [{"subjectId": name, "inputSha256": value["inputSha256"], **value["declarationEvidence"]}
                    for name, value in subjects.items()]
        row = {"id": "R11", "kind": "formal-dependency", "from": endpoint("A", local),
               "to": endpoint("B", target), "justification": "Exact synthetic dependency attribution.",
               "mapping": mapping, "citation": None, "declarationEvidence": evidence}
        self.assertEqual(validate_relations([row], subjects)[0]["kind"], "formal-dependency")
        row["declarationEvidence"] = []
        with self.assertRaisesRegex(ValueError, "attributable evidence"):
            validate_relations([row], subjects)


if __name__ == "__main__":
    unittest.main()
