"""Synthetic public-object readback. No downloads, builds or external checkers."""

import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from source_objects import verify_objects


class ObjectReadbackTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)
        self.revision = "a" * 40
        self.target = "OAI.Fixture.target"
        self.config = {"challenge_module": "ComparatorChallenges.Toy", "solution_module": "Fixture.Source",
                       "theorem_names": [self.target]}
        self.statement = self.save(b"header\nfixture\n")
        self.files = {
            "lean/ComparatorChallenges/Toy.lean": self.statement,
            "lean/ComparatorChallenges/Toy.json": self.save_json(self.config),
            "lean/lake-manifest.json": self.save_json({"packages": [{"name": "mathlib", "rev": self.revision}]}),
            "lean/lean-toolchain": self.save(b"fixture\n"),
            "lean/docs/1.md": self.save(b"../ComparatorChallenges/Toy.lean#L2-L2"),
        }
        source = {"kind": "formal-statement", "challenge": "Toy", "family": 1, "files": self.files,
                  "revision": self.revision, "lines": [2, 2], "rangeSha256": self.save(b"fixture\n"),
                  "solutionModule": "Fixture.Source", "declaration": self.target,
                  "mathlib": self.revision, "toolchain": "fixture"}
        self.inputs = {
            "logs/challenge-files.sha256": self.save((self.statement + "  ComparatorChallenges/Toy.lean\n").encode()),
            "logs/Toy.comparator.json": self.save_json(self.config),
            "logs/Toy.judge.log": self.save(b"synthetic outcome\n"),
        }
        page = f"github.com/openai/math/blob/{self.revision}/lean/ComparatorChallenges/Toy.lean\n"
        self.page = self.save((page + "\n".join(self.inputs)).encode())
        check = {"evidence": {"reportSha256": self.page, "inputs": self.inputs}}
        self.row = {"origin": "external", "inspected": source, "attributedChecks": [check]}
        self.pin = "f" * 64
        self.report = {"sourceDocumentSha256": self.pin, "observations": {"toy": self.row}}

    def save(self, data):
        digest = hashlib.sha256(data).hexdigest()
        (self.root / digest).write_bytes(data)
        return digest

    def save_json(self, value):
        return self.save(json.dumps(value).encode())

    def check(self):
        verify_objects(self.report, self.root, self.pin)

    def test_requires_approved_pilot_and_matching_source_bytes(self):
        self.check()
        with self.assertRaisesRegex(ValueError, "trusted digest"):
            verify_objects(self.report, self.root, "b" * 64)
        for pin in (self.statement, self.page, *self.inputs.values()):
            with self.subTest(pin=pin):
                path = self.root / pin
                data = path.read_bytes()
                path.write_bytes(data + b"!")
                with self.assertRaisesRegex(ValueError, "object mismatch"):
                    self.check()
                path.write_bytes(data)

    def test_different_declaration_or_checker_cannot_use_the_same_report(self):
        source = self.row["inspected"]
        for field, new in (("declaration", "OAI.Fixture.other"), ("lines", [1, 2]),
                           ("solutionModule", "Another.Target"), ("mathlib", "b" * 40)):
            before = source[field]
            source[field] = new
            with self.assertRaises(ValueError):
                self.check()
            source[field] = before
        self.inputs["logs/Toy.comparator.json"] = self.save_json({**self.config, "theorem_names": []})
        with self.assertRaisesRegex(ValueError, "checker target"):
            self.check()

    def test_ambiguous_statement_inventory_is_rejected(self):
        self.inputs["logs/challenge-files.sha256"] = self.save(((self.statement + "  Toy.lean\n") * 2).encode())
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.check()

    def test_only_one_exact_statement_member_is_accepted(self):
        data = b"synthetic statement"
        target = "statements_only/Sample.lean"
        source = {"kind": "statement-only", "member": target, "memberSha256": self.save(data)}
        self.row["inspected"] = source
        self.row["attributedChecks"] = []
        for members, expected in (((target,), True), (("other",), False), ((target, target), False)):
            packed = io.BytesIO()
            with tarfile.open(mode="w:gz", fileobj=packed) as bundle:
                for name in members:
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    bundle.addfile(member, io.BytesIO(data))
            source["archiveSha256"] = self.save(packed.getvalue())
            if expected:
                self.check()
            else:
                with self.assertRaisesRegex(ValueError, "regular statement member"):
                    self.check()


if __name__ == "__main__":
    unittest.main()
