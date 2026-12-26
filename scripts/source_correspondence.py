"""Bind a statement comparison to its exact index, proof scope and Notes inputs."""

import hashlib
import json
import os
import re
import subprocess

from validate_applicability import (
    RECORD, _git_blob, proof_declarations, require, validate, validate_indexed_scope,
)
from source_evidence import preserve_history, validate_pilot

REVIEWS = "docs/source-correspondence.json"
CHECKPOINTS = "reference/formal-methods/checkpoints.md"
FORMAL_ENVIRONMENT_FILES = ("lean-toolchain", "lake-manifest.json", "lakefile.lean")
FORMAL_ENVIRONMENT_SCHEMA = 1
PROOF_LINK = re.compile(
    r"\]\(https://github\.com/pH34r-pH/theorem-library/blob/([0-9a-f]{40})/"
    r"(TheoremLibrary/[A-Za-z0-9_/]+\.lean)(?:#[\w-]+)?\)"
)


def _unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate field in a public reference or correspondence record")
    return data


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def input_digest(record, card, notes):
    """A new explanation, hypothesis, declaration, study state or checkpoint needs review."""
    inputs = {"record": record, "indexCard": card}
    if record["publicReference"]["researchNotes"] is not None:
        inputs["checkpointSource"] = notes
    return _sha(json.dumps(inputs, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def _environment_digest(files):
    payload = {"schemaVersion": FORMAL_ENVIRONMENT_SCHEMA, "files": files}
    return _sha(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def formal_environment(root, binding):
    require(set(binding) == {"schemaVersion", "files", "sha256"}
            and type(binding["schemaVersion"]) is int
            and binding["schemaVersion"] == FORMAL_ENVIRONMENT_SCHEMA,
            "unsupported formal environment binding")
    files = binding["files"]
    require(isinstance(files, dict) and set(files) == set(FORMAL_ENVIRONMENT_FILES)
            and all(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)
                    for value in files.values()), "formal environment requires exact file digests")
    for name, digest in files.items():
        path = root / name
        require(path.is_file() and not path.is_symlink(), f"missing ordinary formal environment file {name}")
        actual = _sha(path.read_bytes().replace(b"\r\n", b"\n"))
        require(actual == digest, f"formal environment file digest mismatch: {name}")
    digest = _environment_digest(files)
    require(binding["sha256"] == digest, "formal environment digest mismatch")
    return digest


def _sections(raw):
    sections = {}
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for heading, body in re.findall(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", text, re.M | re.S):
        anchor = re.sub("[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")
        require(anchor not in sections, f"ambiguous Notes checkpoint {anchor}")
        sections[anchor] = body
    return sections


def _load_checkpoints(notes_root, pin):
    require(set(pin) == {"repository", "commit", "path", "sha256"}
            and pin["repository"] == "pH34r-pH/research-notes" and pin["path"] == CHECKPOINTS
            and re.fullmatch("[0-9a-f]{40}", pin["commit"]) and re.fullmatch("[0-9a-f]{64}", pin["sha256"]),
            "expected one immutable Research Notes checkpoint source")
    if notes_root is None:
        return None
    raw = _git_blob(notes_root, pin["commit"], CHECKPOINTS)
    require(_sha(raw) == pin["sha256"], "Research Notes checkpoint source digest mismatch")
    return _sections(raw)


def _proof_source(record):
    if record["id"] == "FRM-000133":
        proof = record["proof"]
        return {"commit": proof["sourceCommit"], "sha256": {proof["sourcePath"]: proof["sourceSha256"]}}
    return record["proofSource"]


def _check_handoff(root, checkpoint, sections, proof):
    anchor = checkpoint.split("#", 1)[1]
    require(anchor in sections, f"missing Research Notes checkpoint {anchor}")
    links = PROOF_LINK.findall(sections[anchor])
    for path, digest in proof["sha256"].items():
        commits = [commit for commit, target in links if target == path]
        require(len(commits) == 1, f"missing or ambiguous Notes proof link for {path} in {anchor}")
        require(_sha(_git_blob(root, commits[0], path)) == digest,
                f"Notes proof bytes differ for {path} in {anchor}")


def _comparison(record, card, notes, review, environment_sha256):
    identifier = record["id"]
    require(set(review) == {"inputSha256", "environmentSha256", "finding"}
            and isinstance(review["finding"], str) and review["finding"].strip(),
            f"missing source comparison for {identifier}")
    digest = input_digest(record, card, notes)
    require(digest == review["inputSha256"],
            f"{identifier} correspondence changed. Recheck the statement, hypotheses and sources "
            f"before recording inputSha256 {digest}")
    require(review["environmentSha256"] == environment_sha256,
            f"{identifier} formal environment binding is stale")


def _result(root, path, record, notes, sections, review):
    if path == RECORD.as_posix():
        validate(root, record)
    else:
        validate_indexed_scope(root, record)
    proof = _proof_source(record)
    public = record["publicReference"]
    checkpoint = public["researchNotes"]
    if checkpoint:
        checkpoint = checkpoint.replace("/blob/main/", f"/blob/{notes['commit']}/")
        if sections is not None:
            _check_handoff(root, checkpoint, sections, proof)
    return {
        "indexLabel": public["indexLabel"], "aliases": public["aliases"], "record": path,
        "proofSource": proof, "declarations": proof_declarations(record),
        "formalScope": record["formalScope"], "studyHandoff": record["studyHandoff"],
        "researchCheckpoint": checkpoint, "sourceComparison": review,
        "formalEnvironmentSha256": review["environmentSha256"],
    }


def _compare_history(root, pilot, base):
    # CI supplies an exact base. Locally check the working copy as well
    # as the latest committed change against the preceding file revision.
    if base:
        revisions = [base]
    else:
        revisions = subprocess.check_output(
            ["git", "--no-replace-objects", "log", "-2", "--first-parent", "--format=%H", "--", REVIEWS],
            cwd=root, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, timeout=30,
        ).decode("ascii").splitlines()
        require(revisions, "missing source correspondence history")
    for revision in revisions:
        prior = json.loads(_git_blob(root, revision, REVIEWS), object_pairs_hook=_unique)
        if "sourceEvidence" in prior:
            preserve_history(pilot, prior["sourceEvidence"])


def correspondence(root, records, cards, notes_root=None, *, base=""):
    doc = load_json(root / REVIEWS)
    require(set(doc) == {"schemaVersion", "researchNotes", "formalEnvironment", "comparisons", "sourceEvidence"}
            and type(doc["schemaVersion"]) is int and doc["schemaVersion"] == 3,
            "unsupported source correspondence schema")
    notes, comparisons = doc["researchNotes"], doc["comparisons"]
    environment_sha256 = formal_environment(root, doc["formalEnvironment"])
    require(set(comparisons) == {record["id"] for record in records.values()},
            "missing or extra source correspondence comparisons")
    sections = _load_checkpoints(notes_root, notes)
    results = {}
    for path, record in records.items():
        identifier = record["id"]
        review = comparisons[identifier]
        _comparison(record, cards[record["publicReference"]["indexLabel"]], notes,
                    review, environment_sha256)
        results[identifier] = _result(root, path, record, notes, sections, review)
    _compare_history(root, doc["sourceEvidence"], base)
    pilot = validate_pilot(root, doc["sourceEvidence"], results)
    return {
        "schemaVersion": 1, "scope": "source-correspondence", "researchNotes": notes,
        "sourceEvidence": pilot,
        "formalEnvironmentSha256": environment_sha256,
        "checkpointVerification": "checked" if sections is not None else "not-requested",
        "kernelVerification": "separate", "ownerApproval": "separate", "results": results,
    }
