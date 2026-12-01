"""Independent cases for the proof candidate specification (spec/features/proof-candidate).

Cases are named ``test_pc_<nnn>_...`` after the cases in ``build/proof-candidate/tests.md``. Everything is synthetic:
a temporary Git repository holding invented proof sources, an invented toolchain pin and invented compiled-module
bytes. No Lean installation is needed. Expected digests are computed here, never by calling the tool.
"""

import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

from stage_proof_candidate import stage

SCRIPT = Path(__file__).resolve().with_name("stage_proof_candidate.py")
FIXED = ("LICENSE", "NOTICE", "INDEX.md", "PUBLIC_CORE.md", "TheoremLibrary.lean", "lean-toolchain", "lakefile.lean",
         "lake-manifest.json", "Mutate.lean", "reports/mutation-upstream-fixture.json",
         "scripts/fixtures/ApplicabilityBoundary.lean", "scripts/fixtures/PublicTheoremInventory.lean")
SOURCES = {"TheoremLibrary/Sample.lean": b"sample source\n", "TheoremLibrary/Deep/Nested.lean": b"nested source\n",
           "TheoremLibrary/Deep/data.json": b"{}\n", "docs/applicability/record.json": b'{"record": 1}\n'}
MATHLIB = "c" * 40
LEAN = "Lean (version 4.34.0-rc2, invented build)"
TOOLCHAIN = "leanprover/lean4:v4.34.0-rc2"


class ProofCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "checkout"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "core.symlinks", "false")
        self.contents = {name: f"fixed {name}\n".encode() for name in FIXED}
        self.contents["lean-toolchain"] = (TOOLCHAIN + "\n").encode()
        self.contents["lake-manifest.json"] = json.dumps({"packages": [{"name": "other", "rev": "d" * 40},
                                                                       {"name": "mathlib", "rev": MATHLIB}]}).encode()
        self.contents.update(SOURCES)
        self.contents[".gitignore"] = b"/.lake/\n"
        self.contents[".github/workflows/lean.yml"] = b"name: Lean\n"
        self.contents[".github/workflows/other.yml"] = b"name: Other\n"
        self.contents["scripts/stage_proof_candidate.py"] = SCRIPT.read_bytes()
        self.write_all()
        self.commit("Invented proof inputs")
        self.build = self.root / ".lake/build/lib/lean"
        self.compiled = {"TheoremLibrary.olean": b"root bytes", "TheoremLibrary/Sample.olean": b"sample bytes",
                         "TheoremLibrary/Deep/Nested.olean": b"nested bytes"}
        for name, data in self.compiled.items():
            path = self.build / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True)

    def write_all(self):
        for name, data in self.contents.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def commit(self, message):
        self.git("add", "-A")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-q", "--no-gpg-sign", "-m", message)
        self.sha = self.git("rev-parse", "HEAD").strip()

    def output(self, name="output.tar.gz"):
        return self.directory / name

    def stage(self, lean=LEAN, sha=None, name="output.tar.gz"):
        output = self.output(name)
        stage(self.root, output, self.sha if sha is None else sha, lean)
        return output

    def refuses(self, message, **kwargs):
        output = self.output(kwargs.pop("name", "refused.tar.gz"))
        with self.assertRaisesRegex(ValueError, message):
            stage(self.root, output, kwargs.pop("sha", self.sha), kwargs.pop("lean", LEAN))
        self.assertFalse(output.exists())

    def receipt(self, bundle):
        with tarfile.open(bundle) as archive:
            return json.load(archive.extractfile("proof-receipt.json"))

    def amend(self, mutate):
        """Change the committed inputs and rebuild the clean worktree."""
        mutate(self.contents)
        for path in [p for p in self.root.rglob("*") if p.is_file() and ".git" not in p.relative_to(self.root).parts
                     and ".lake" not in p.relative_to(self.root).parts]:
            path.unlink()
        self.write_all()
        self.commit("Amended inputs")


class SourceTests(ProofCase):
    def test_pc_001_the_source_must_be_the_full_checked_out_revision(self):
        self.assertTrue(self.stage().exists())
        other = self.sha
        for value in (other.upper(), other[:12], other + "0", "", "b" * 40, "main", "HEAD"):
            with self.subTest(sha=value[:12]):
                self.refuses("proof candidate source must match the full checked-out revision", sha=value)
        self.contents["INDEX.md"] = b"another\n"
        self.write_all()
        self.commit("Later")
        self.refuses("proof candidate source must match the full checked-out revision", sha=other)
        self.assertTrue(self.stage(name="later.tar.gz").exists())

    def test_pc_002_changes_inside_the_proof_scope_refuse_and_changes_outside_do_not(self):
        scoped = ("INDEX.md", "TheoremLibrary/Sample.lean", "docs/applicability/record.json", "scripts/stage_proof_candidate.py",
                  "lean-toolchain", "Mutate.lean", ".github/workflows/lean.yml")
        for name in scoped:
            with self.subTest(modified=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b"changed\n")
                self.refuses("proof candidate requires clean proof source inputs:\n.*" + name.replace(".", "\\."))
                path.write_bytes(original)
        for name in ("TheoremLibrary/Extra.lean", "scripts/untracked.py", "docs/applicability/new.md", "LICENSE.extra"):
            with self.subTest(untracked=name):
                path = self.root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"x")
                if name == "LICENSE.extra":
                    self.assertTrue(self.stage(name="outside.tar.gz").exists())
                else:
                    self.refuses("proof candidate requires clean proof source inputs")
                path.unlink()
        (self.root / "INDEX.md").write_bytes(b"staged change\n")
        self.git("add", "INDEX.md")
        self.refuses("proof candidate requires clean proof source inputs")
        self.git("reset", "-q", "--hard")
        (self.root / "README.md").write_bytes(b"outside the scope\n")
        (self.root / ".github/workflows/other.yml").write_bytes(b"name: Changed\n")
        (self.root / "notes").mkdir()
        (self.root / "notes" / "scratch.txt").write_bytes(b"x")
        self.assertTrue(self.stage(name="fine.tar.gz").exists())
        self.assertTrue(self.build.is_dir())


class InputTests(ProofCase):
    def test_pc_003_the_inputs_are_the_fixed_files_and_the_committed_lean_and_json_sources(self):
        expected = {"source/" + name for name in (*FIXED, *SOURCES)}
        with tarfile.open(self.stage()) as archive:
            names = set(archive.getnames())
        self.assertEqual({name for name in names if name.startswith("source/")}, expected)
        self.contents.update({"TheoremLibrary/notes.md": b"n", "TheoremLibrary/Deep/data.txt": b"t", "docs/applicability/summary.md": b"s",
                              "docs/other.json": b"{}", "docs/applicability/sub/inner.json": b"{}", "docs/applicability/x.lean": b"l",
                              "README.md": b"r", "scripts/helper.json": b"{}"})
        self.write_all()
        self.commit("More files")
        with tarfile.open(self.stage(name="more.tar.gz")) as archive:
            names = {name for name in archive.getnames() if name.startswith("source/")}
        self.assertEqual(names, expected | {"source/docs/applicability/sub/inner.json", "source/docs/applicability/x.lean"})
        for name in FIXED:
            with self.subTest(missing=name):
                self.amend(lambda c: c.pop(name, None))
                self.refuses("^missing required proof source inputs$", name="missing-" + name.replace("/", "_") + ".tar.gz")
                self.contents[name] = b"restored\n"
                if name == "lean-toolchain":
                    self.contents[name] = (TOOLCHAIN + "\n").encode()
                if name == "lake-manifest.json":
                    self.contents[name] = json.dumps({"packages": [{"name": "mathlib", "rev": MATHLIB}]}).encode()
                self.amend(lambda c: None)
        with tarfile.open(self.stage(name="again.tar.gz")) as archive:
            self.assertEqual(archive.extractfile("source/INDEX.md").read(), self.contents["INDEX.md"])

    def test_pc_004_a_git_object_that_is_not_a_regular_file_is_refused_and_executables_are_not(self):
        link = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=self.root, input="../INDEX.md", text=True, capture_output=True,
                              check=True).stdout.strip()
        self.git("update-index", "--add", "--cacheinfo", f"120000,{link},TheoremLibrary/Link.lean")
        (self.root / "TheoremLibrary" / "Link.lean").write_bytes(b"../INDEX.md")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-q", "--no-gpg-sign", "-m", "link")
        self.sha = self.git("rev-parse", "HEAD").strip()
        self.refuses("^proof input must be a regular Git blob: TheoremLibrary/Link\\.lean$")
        self.git("rm", "-q", "-f", "TheoremLibrary/Link.lean")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-q", "--no-gpg-sign", "-m", "unlink")
        self.sha = self.git("rev-parse", "HEAD").strip()
        self.git("update-index", "--chmod=+x", "TheoremLibrary/Sample.lean")
        (self.root / "TheoremLibrary" / "Sample.lean").chmod(0o755)  # keep the working tree clean where file modes are tracked
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-q", "--no-gpg-sign", "-m", "mode")
        self.sha = self.git("rev-parse", "HEAD").strip()
        self.assertIn("source/TheoremLibrary/Sample.lean", self.receipt(self.stage())["files_sha256"])


class PinTests(ProofCase):
    def test_pc_005_the_observed_lean_version_must_match_the_toolchain_pin(self):
        self.assertTrue(self.stage().exists())
        for lean in ("Lean (version 4.35.0, invented)", "Lean (version 4.34.0, invented)", "Lean (version 4.34.0-rc2 invented)",
                     "Lean (4.34.0-rc2, invented)", "", "version 4.34.0-rc20, invented", "Lean version 4.34.0-rc2"):
            with self.subTest(lean=lean):
                self.refuses("^observed Lean version does not match the source pin$", lean=lean)
        self.assertTrue(self.stage(lean="Lean (version 4.34.0-rc2, anything else)", name="other.tar.gz").exists())
        self.assertTrue(self.stage(lean="prefix version 4.34.0-rc2, suffix", name="loose.tar.gz").exists())
        for pin in ("leanprover/lean4:nightly-2026-01-01", "lean4:v4.34.0-rc2", "4.34.0-rc2", "leanprover/lean4:v"):
            with self.subTest(pin=pin):
                self.amend(lambda c: c.update({"lean-toolchain": (pin + "\n").encode()}))
                self.refuses("^observed Lean version does not match the source pin$")
        self.amend(lambda c: c.update({"lean-toolchain": b"leanprover/lean4:v4.34.0-rc2\r\n"}))
        self.assertTrue(self.stage(name="crlf.tar.gz").exists())

    def test_pc_006_the_lake_manifest_names_exactly_one_exact_mathlib_revision(self):
        def manifest(*packages):
            return json.dumps({"packages": list(packages)}).encode()

        message = "^expected an exact Mathlib revision in the pinned Lake manifest$"
        for packages in ((), ({"name": "other", "rev": MATHLIB},), ({"name": "mathlib", "rev": MATHLIB}, {"name": "mathlib", "rev": "e" * 40}),
                         ({"name": "mathlib", "rev": "main"},), ({"name": "mathlib", "rev": "C" * 40},), ({"name": "mathlib", "rev": "c" * 39},),
                         ({"name": "Mathlib", "rev": MATHLIB},)):
            with self.subTest(packages=str(packages)[:50]):
                self.amend(lambda c: c.update({"lake-manifest.json": manifest(*packages)}))
                self.refuses(message)
        self.amend(lambda c: c.update({"lake-manifest.json": manifest({"name": "a", "rev": "1"}, {"name": "mathlib", "rev": MATHLIB},
                                                                      {"name": "b", "rev": "2"})}))
        self.assertEqual(self.receipt(self.stage())["mathlib_revision"], MATHLIB)


class ModuleTests(ProofCase):
    def test_pc_007_every_public_module_needs_a_compiled_file_and_sidecars_travel_with_it(self):
        for name in self.compiled:
            with self.subTest(missing=name):
                path = self.build / name
                data = path.read_bytes()
                path.unlink()
                self.refuses(f"^missing compiled proof module: {name.replace('.', chr(92) + '.')}$")
                path.write_bytes(data)
        path = self.build / "TheoremLibrary/Sample.olean"
        path.write_bytes(b"")
        self.refuses("^missing compiled proof module: TheoremLibrary/Sample\\.olean$")
        path.unlink()
        path.mkdir()
        self.refuses("^missing compiled proof module: TheoremLibrary/Sample\\.olean$")
        path.rmdir()
        path.write_bytes(self.compiled["TheoremLibrary/Sample.olean"])
        (self.build / "TheoremLibrary/Sample.olean.private").write_bytes(b"private bytes")
        (self.build / "TheoremLibrary/Sample.olean.server").write_bytes(b"server bytes")
        (self.build / "TheoremLibrary/Sample.olean.ilean").write_bytes(b"ignored bytes")
        (self.build / "Unrelated.olean").write_bytes(b"unrelated bytes")
        (self.build / "TheoremLibrary/Orphan.olean").write_bytes(b"orphan bytes")
        names = set(self.receipt(self.stage())["files_sha256"])
        compiled = {"lib/lean/" + name for name in self.compiled}
        self.assertEqual({name for name in names if name.startswith("lib/")},
                         compiled | {"lib/lean/TheoremLibrary/Sample.olean.private", "lib/lean/TheoremLibrary/Sample.olean.server"})
        (self.build / "TheoremLibrary/Sample.olean.private").unlink()
        (self.build / "TheoremLibrary/Sample.olean.private").mkdir()
        self.assertNotIn("lib/lean/TheoremLibrary/Sample.olean.private", self.receipt(self.stage(name="nodir.tar.gz"))["files_sha256"])
        self.contents["TheoremLibrary/Added.lean"] = b"added\n"
        self.write_all()
        self.commit("Added module")
        self.refuses("^missing compiled proof module: TheoremLibrary/Added\\.olean$")
        self.contents.pop("TheoremLibrary/Added.lean")
        self.contents["TheoremLibrary/Data.json"] = b"{}\n"
        self.contents.pop("TheoremLibrary/Added.lean", None)
        (self.root / "TheoremLibrary/Added.lean").unlink()
        self.write_all()
        self.commit("Only data")
        self.assertTrue(self.stage(name="data.tar.gz").exists())


class BundleTests(ProofCase):
    def test_pc_008_the_receipt_lists_every_bundled_file_with_its_digest(self):
        bundle = self.stage()
        with tarfile.open(bundle) as archive:
            raw = archive.extractfile("proof-receipt.json").read()
            receipt = json.loads(raw)
            self.assertEqual(raw, (json.dumps(receipt, indent=2) + "\n").encode())
            self.assertEqual(list(receipt), ["schema_version", "source_revision", "lean_toolchain", "lean_version", "mathlib_revision",
                                             "files_sha256"])
            self.assertEqual((receipt["schema_version"], receipt["source_revision"], receipt["lean_toolchain"], receipt["lean_version"],
                              receipt["mathlib_revision"]), (1, self.sha, TOOLCHAIN, LEAN, MATHLIB))
            expected = {"source/" + name: self.contents[name] for name in (*FIXED, *SOURCES)}
            expected.update({"lib/lean/" + name: data for name, data in self.compiled.items()})
            self.assertEqual(receipt["files_sha256"], {name: hashlib.sha256(data).hexdigest() for name, data in sorted(expected.items())})
            self.assertEqual(list(receipt["files_sha256"]), sorted(receipt["files_sha256"]))
            self.assertEqual(set(archive.getnames()), {"proof-receipt.json", *receipt["files_sha256"]})
            for name, data in expected.items():
                self.assertEqual(archive.extractfile(name).read(), data)
        padded = LEAN + "  \n"
        self.assertEqual(self.receipt(self.stage(lean=padded, name="verbatim.tar.gz"))["lean_version"], padded)

    def test_pc_009_the_bundle_is_a_reproducible_archive_that_is_never_overwritten(self):
        first, second = self.stage(), self.stage(name="second.tar.gz")
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with gzip.open(first) as stream:
            tar_bytes = stream.read()
        raw = first.read_bytes()
        self.assertEqual(raw[:2], b"\x1f\x8b")
        self.assertEqual(raw[4:8], b"\x00\x00\x00\x00")
        self.assertEqual(raw[3] & 8, 0)
        with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as archive:
            members = archive.getmembers()
        self.assertEqual([member.name for member in members], sorted(member.name for member in members))
        for member in members:
            self.assertEqual((member.mtime, member.uid, member.gid, member.uname, member.gname), (0, 0, 0, "", ""))
            self.assertEqual(member.type, tarfile.REGTYPE)
        original = first.read_bytes()
        with self.assertRaises(FileExistsError):
            self.stage()
        self.assertEqual(first.read_bytes(), original)
        shutil.rmtree(self.build / "TheoremLibrary")
        before = set(self.directory.iterdir())
        self.refuses("missing compiled proof module")
        self.assertEqual(set(self.directory.iterdir()), before)
        self.contents["INDEX.md"] = b"changed index\n"
        self.write_all()
        self.commit("Changed")
        (self.build / "TheoremLibrary").mkdir()
        for name, data in self.compiled.items():
            (self.build / name).parent.mkdir(parents=True, exist_ok=True)
            (self.build / name).write_bytes(data)
        self.assertNotEqual(self.stage(name="third.tar.gz").read_bytes(), original)


class CommandTests(ProofCase):
    def run_tool(self, *arguments):
        return subprocess.run([sys.executable, "-B", str(self.root / "scripts" / "stage_proof_candidate.py"), *arguments],
                              capture_output=True, text=True, check=False)

    def test_pc_010_the_command_stages_quietly_or_rejects_with_one_line(self):
        output = self.output("command.tar.gz")
        done = self.run_tool("--source-sha", self.sha, "--lean-version", "  " + LEAN + "\n", "--output", str(output))
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))
        self.assertEqual(self.receipt(output)["lean_version"], LEAN)
        done = self.run_tool("--source-sha", self.sha, "--lean-version", LEAN, "--output", str(output))
        self.assertEqual((done.returncode, done.stdout), (1, ""))
        self.assertRegex(done.stderr, r"^Proof candidate rejected: .*command\.tar\.gz.*\n$")
        refused = self.output("refused.tar.gz")
        for arguments, message in ((("--source-sha", "b" * 40, "--lean-version", LEAN), "proof candidate source must match the full checked-out revision"),
                                   (("--source-sha", self.sha, "--lean-version", "Lean (version 9.9.9, x)"),
                                    "observed Lean version does not match the source pin")):
            with self.subTest(message=message):
                done = self.run_tool(*arguments, "--output", str(refused))
                self.assertEqual((done.returncode, done.stdout, done.stderr), (1, "", f"Proof candidate rejected: {message}\n"))
                self.assertFalse(refused.exists())
        shutil.rmtree(self.root / ".lake")
        done = self.run_tool("--source-sha", self.sha, "--lean-version", LEAN, "--output", str(refused))
        self.assertEqual((done.returncode, done.stdout), (1, ""))
        self.assertTrue(done.stderr.startswith("Proof candidate rejected: missing compiled proof module: "))
        for arguments in ((), ("--source-sha", self.sha), ("--source-sha", self.sha, "--lean-version", LEAN),
                          ("--lean-version", LEAN, "--output", str(refused))):
            with self.subTest(arguments=arguments[:2]):
                done = self.run_tool(*arguments)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertIn("usage:", done.stderr)


if __name__ == "__main__":
    unittest.main()
