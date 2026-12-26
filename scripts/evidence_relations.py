"""Validate explicit, non-compositional evidence relations between scoped subjects."""

import re
from pathlib import PurePosixPath

HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
QUALIFIED = re.compile(r"[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)+")
KINDS = {"shared-machinery", "analogy", "specialization", "paper-implication",
         "formal-dependency", "empirical-applicability"}
SUBJECT_FIELDS = {"inputSha256", "domain", "hypotheses", "definitions", "origin"}
DECLARATION_FIELDS = {"checkReference", "checkSha256", "sourceCommit", "sourcePath",
                      "sourceSha256", "module", "declaration"}
MAPPING_FIELDS = {"domain", "hypotheses", "definitions"}


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _path(value):
    parts = PurePosixPath(value).parts if _text(value) else ()
    return bool(parts) and "\\" not in value and not value.startswith("/") and ".." not in parts


def _strings(values):
    return (isinstance(values, list) and all(_text(value) for value in values)
            and len(values) == len(set(values)))


def _check_declaration(item):
    _need(isinstance(item, dict) and set(item) == DECLARATION_FIELDS, "invalid declaration evidence fields")
    _need(_text(item["checkReference"]) and _matches(HEX64, item["checkSha256"]),
          "declaration evidence requires a check reference and SHA-256")
    _need(_matches(HEX40, item["sourceCommit"]) and _matches(HEX64, item["sourceSha256"]),
          "declaration evidence requires exact source pins")
    _need(_path(item["sourcePath"]) and _matches(QUALIFIED, item["module"])
          and _matches(QUALIFIED, item["declaration"])
          and item["declaration"].startswith(item["module"] + ".")
          and item["sourcePath"] == item["module"].replace(".", "/") + ".lean",
          "declaration evidence must name an exact module, declaration and source path")


def _subjects(subjects):
    _need(isinstance(subjects, dict), "subjects must be an ID-keyed object")
    for identifier, subject in subjects.items():
        _need(_text(identifier) and isinstance(subject, dict), "invalid subject ID or record")
        extra = set(subject) - SUBJECT_FIELDS - {"declarationEvidence"}
        _need(not extra and SUBJECT_FIELDS <= set(subject), f"unsupported subject fields for {identifier}")
        _need(_matches(HEX64, subject["inputSha256"]), f"invalid subject input pin for {identifier}")
        _need(_text(subject["domain"]) and _strings(subject["hypotheses"])
              and _strings(subject["definitions"]), f"invalid subject scope for {identifier}")
        _need(isinstance(subject["origin"], str) and subject["origin"] in {"external", "local"},
              f"invalid subject origin for {identifier}")
        if "declarationEvidence" in subject:
            _need(subject["origin"] == "local", "only local subjects may carry declaration evidence")
            _check_declaration(subject["declarationEvidence"])


def _endpoint(value, subjects):
    _need(isinstance(value, dict) and set(value) == {"id", "inputSha256"}, "invalid relation endpoint")
    identifier = value["id"]
    _need(_text(identifier) and identifier in subjects
          and value["inputSha256"] == subjects[identifier]["inputSha256"],
          "relation endpoint is missing or has a stale input pin")
    return subjects[identifier]


def _citation(value):
    fields = {"repository", "commit", "path", "recordId", "sha256"}
    _need(isinstance(value, dict) and set(value) == fields, "cited relation requires an exact source citation")
    _need(_text(value["repository"]) and _matches(HEX40, value["commit"]) and _path(value["path"])
          and _text(value["recordId"]) and _matches(HEX64, value["sha256"]), "invalid source citation")


def _mapping(value, source, target):
    _need(isinstance(value, dict) and set(value) == MAPPING_FIELDS, "inferential relation requires complete mappings")
    domain = value["domain"]
    _need(isinstance(domain, dict) and set(domain) == {"from", "to", "openObligation"}
          and domain["from"] == source["domain"] and domain["to"] == target["domain"],
          "domain mapping must name both exact subject domains")
    obligations = []
    if source["domain"] != target["domain"]:
        _need(_text(domain["openObligation"]), "domain change must remain an explicit open obligation")
        obligations.append(domain["openObligation"])
    else:
        _need(domain["openObligation"] is None, "identical domains cannot carry a domain-change obligation")
    for field in ("hypotheses", "definitions"):
        rows = value[field]
        _need(isinstance(rows, list), f"{field} mappings must be a list")
        left, right = [], []
        for row in rows:
            _need(isinstance(row, dict) and set(row) == {"from", "to", "openObligation"}
                  and (row["from"] is None or _text(row["from"]))
                  and (row["to"] is None or _text(row["to"]))
                  and (row["from"] is not None or row["to"] is not None), f"invalid {field} mapping")
            if row["from"] is not None:
                left.append(row["from"])
            if row["to"] is not None:
                right.append(row["to"])
            if row["from"] is None or row["to"] is None:
                _need(_text(row["openObligation"]), f"unmapped {field} must remain open")
                obligations.append(row["openObligation"])
            else:
                _need(row["openObligation"] is None, f"mapped {field} cannot carry a missing-endpoint obligation")
        _need(len(left) == len(set(left)) and set(left) == set(source[field]),
              f"{field} mappings omit or duplicate source entries")
        _need(len(right) == len(set(right)) and set(right) == set(target[field]),
              f"{field} mappings omit or duplicate target entries")
    return obligations


def _formal_evidence(value, endpoints, subjects):
    local = {identifier for identifier, subject in endpoints if subject["origin"] == "local"}
    _need(local and isinstance(value, list) and len(value) == len(local),
          "formal dependency needs attributable evidence for each local endpoint")
    found = set()
    for item in value:
        _need(isinstance(item, dict) and set(item) == DECLARATION_FIELDS | {"subjectId", "inputSha256"},
              "invalid formal dependency evidence")
        identifier = item["subjectId"]
        _need(_text(identifier) and identifier in local and identifier not in found
              and item["inputSha256"] == subjects[identifier]["inputSha256"],
              "formal dependency evidence is not bound to its local subject")
        declaration = {key: item[key] for key in DECLARATION_FIELDS}
        _check_declaration(declaration)
        _need(subjects[identifier].get("declarationEvidence") == declaration,
              "formal dependency evidence differs from retained local subject metadata")
        found.add(identifier)
    _need(found == local, "formal dependency omits a local endpoint declaration")


def validate_relations(rows, subjects):
    """Return validated row summaries; relations are scoped and never composed or promoted."""
    _subjects(subjects)
    _need(isinstance(rows, list), "relations must be a list")
    summaries, seen = [], set()
    for row in rows:
        _need(isinstance(row, dict), "relation must be an object")
        kind = row.get("kind")
        fields = {"id", "kind", "from", "to", "justification", "mapping", "citation", "declarationEvidence"}
        if kind == "empirical-applicability":
            fields.add("status")
        _need(isinstance(kind, str) and kind in KINDS and set(row) == fields,
              "unsupported relation kind or fields")
        _need(_matches(IDENTIFIER, row["id"]) and row["id"] not in seen, "invalid or duplicate relation ID")
        _need(_text(row["justification"]) and len(row["justification"].strip()) <= 240,
              "relation needs a short justification")
        source = _endpoint(row["from"], subjects)
        target = _endpoint(row["to"], subjects)
        obligations = []
        if kind in {"shared-machinery", "analogy", "empirical-applicability"}:
            _need(row["mapping"] is None and row["citation"] is None and row["declarationEvidence"] is None,
                  "non-inferential relation cannot carry mappings or promote evidence")
            if kind == "empirical-applicability":
                _need(row["status"] == "unmeasured", "empirical applicability must remain unmeasured")
        elif kind in {"specialization", "paper-implication"}:
            _citation(row["citation"])
            _need(row["declarationEvidence"] is None, "cited relation is not local proof evidence")
            obligations = _mapping(row["mapping"], source, target)
        else:
            _need(row["citation"] is None, "formal dependency cannot promote a citation into local proof")
            obligations = _mapping(row["mapping"], source, target)
            _formal_evidence(row["declarationEvidence"],
                             ((row["from"]["id"], source), (row["to"]["id"], target)), subjects)
        seen.add(row["id"])
        summary = {"id": row["id"], "kind": kind, "from": row["from"], "to": row["to"],
                   "qualification": "reference-only",
                   "justification": row["justification"], "mapping": row["mapping"],
                   "citation": row["citation"], "declarationEvidence": row["declarationEvidence"],
                   "openObligations": obligations,
                   "scope": {"from": {"domain": source["domain"], "hypotheses": source["hypotheses"],
                                       "definitions": source["definitions"]},
                             "to": {"domain": target["domain"], "hypotheses": target["hypotheses"],
                                     "definitions": target["definitions"]}}}
        if kind == "empirical-applicability":
            summary["status"] = "unmeasured"
        summaries.append(summary)
    return summaries
