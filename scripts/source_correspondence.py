"""Bind a statement comparison to its exact index, proof scope and Notes inputs."""

import hashlib
import json
import re

from validate_applicability import (
    RECORD, _git_blob, proof_declarations, require, validate, validate_indexed_scope,
)

REVIEWS = "docs/source-correspondence.json"
CHECKPOINTS = "reference/formal-methods/checkpoints.md"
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


def _comparison(record, card, notes, review):
    identifier = record["id"]
    require(set(review) == {"inputSha256", "finding"} and isinstance(review["finding"], str)
            and review["finding"].strip(), f"missing source comparison for {identifier}")
    digest = input_digest(record, card, notes)
    require(digest == review["inputSha256"],
            f"{identifier} correspondence changed. Recheck the statement, hypotheses and sources "
            f"before recording inputSha256 {digest}")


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
    }


def correspondence(root, records, cards, notes_root=None):
    doc = load_json(root / REVIEWS)
    require(set(doc) == {"schemaVersion", "researchNotes", "comparisons"}
            and type(doc["schemaVersion"]) is int and doc["schemaVersion"] == 1,
            "unsupported source correspondence schema")
    notes, comparisons = doc["researchNotes"], doc["comparisons"]
    require(set(comparisons) == {record["id"] for record in records.values()},
            "missing or extra source correspondence comparisons")
    sections = _load_checkpoints(notes_root, notes)
    results = {}
    for path, record in records.items():
        identifier = record["id"]
        review = comparisons[identifier]
        _comparison(record, cards[record["publicReference"]["indexLabel"]], notes, review)
        results[identifier] = _result(root, path, record, notes, sections, review)
    return {
        "schemaVersion": 1, "scope": "source-correspondence", "researchNotes": notes,
        "checkpointVerification": "checked" if sections is not None else "not-requested",
        "kernelVerification": "separate", "ownerApproval": "separate", "results": results,
    }
