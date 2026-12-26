"""Check the applicability records against the public index and render Lean checks."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from validate_applicability import ROOT, _git_blob, proof_declarations, require
from source_correspondence import correspondence, load_json
from source_objects import verify_objects


RECORDS = "docs/applicability"
IDENTIFIER = re.compile(r"FRM-[0-9]{6}|LIB-[A-Z]+-[0-9]{3}")
LEAN_NAME = re.compile(r"TheoremLibrary(?:\.[A-Za-z_][A-Za-z0-9_']*)+")
RESEARCH_NOTES = "https://github.com/pH34r-pH/research-notes/blob/main/reference/formal-methods/checkpoints.md#"


def _read(root, path):
    return (root / path).read_text(encoding="utf-8")


def _load_records(root):
    return {path.relative_to(root).as_posix(): load_json(path)
            for path in sorted((root / RECORDS).glob("*.json"))}


def _label_ids(label):
    identifiers = []
    for part in label.split(" / "):
        primary, *suffixes = part.split("/")
        identifiers.append(primary)
        if suffixes:
            require(primary.startswith("LIB-") and len(suffixes) == 1
                    and re.fullmatch(r"[0-9]{3}", suffixes[0]), f"invalid combined identifier {part}")
            identifiers.append(primary.rsplit("-", 1)[0] + "-" + suffixes[0])
    require(all(IDENTIFIER.fullmatch(value) for value in identifiers)
            and len(set(identifiers)) == len(identifiers), f"invalid or duplicate index labels {label}")
    return set(identifiers)


def _declared_ids(record):
    identifier = record["id"]
    public = record.get("publicReference")
    if public is None:
        return {identifier: {record["proof"]["declaration"]}}
    declarations = [record["proof"], *public["relatedDeclarations"]]
    names = {declaration["declaration"] for declaration in declarations}
    require(len(names) == len(declarations), f"duplicate declaration for {identifier}")
    bindings = {identifier: names}
    for alias, targets in public["aliases"].items():
        require(alias != identifier and IDENTIFIER.fullmatch(alias)
                and isinstance(targets, list) and targets and set(targets) <= names
                and len(set(targets)) == len(targets), f"invalid alias binding {alias}")
        bindings[alias] = set(targets)
    require(set(bindings) == _label_ids(public["indexLabel"]), f"index identifiers differ for {identifier}")
    return bindings


def _add_bindings(target, bindings):
    for identifier, declarations in bindings.items():
        require(identifier not in target, f"duplicate or conflicting stable identifier {identifier}")
        target[identifier] = declarations


def _public_modules(root):
    imports = re.findall(r"^import[ \t]+(TheoremLibrary\.[\w.]+)[ \t]*(?:--[^\n]*)?$",
                         _read(root, "TheoremLibrary.lean"), re.M)
    inventory = re.findall(r"^- `(TheoremLibrary\.[\w.]+)` —", _read(root, "PUBLIC_CORE.md"), re.M)
    require(imports and len(set(imports)) == len(imports) and len(set(inventory)) == len(inventory)
            and set(imports) == set(inventory), "PUBLIC_CORE module inventory differs from the public imports")
    for module in imports:
        require((root / (module.replace(".", "/") + ".lean")).is_file(), f"missing public module source {module}")
    return set(imports)


def _index_cards(root):
    index = _read(root, "INDEX.md")
    cards = re.findall(r"^(### ([^\n]+) — [^\n]+\n.*?)(?=^#{2,3} |\Z)", index, re.M | re.S)
    require(len({label for _, label in cards}) == len(cards), "duplicate index heading")
    return {label: card for card, label in cards}


def _check_source(root, declaration, exported):
    module, name = declaration["module"], declaration["declaration"]
    require(LEAN_NAME.fullmatch(module) and LEAN_NAME.fullmatch(name), "invalid qualified Lean name")
    path = module.replace(".", "/") + ".lean"
    require(declaration["sourcePath"] == path and (root / path).is_file(), f"missing or mismatched declaration source {path}")
    require(module in exported, f"declaration module is missing from the public imports {module}")
    return path


def _check_card(root, path, record, cards, exported):
    require(type(record["schemaVersion"]) is int and record["schemaVersion"] == 1
            and IDENTIFIER.fullmatch(record["id"]), f"unsupported public reference {path}")
    public = record["publicReference"]
    label = public["indexLabel"]
    require(public["publicImport"] is True and label in cards, f"missing public index entry {label}")
    card = cards.pop(label)
    declarations = proof_declarations(record)
    sources = {_check_source(root, item, exported) for item in declarations}
    links = set(re.findall(r"\]\((TheoremLibrary/[^ )]+\.lean)\)", card))
    require(sources == links and f"]({path})" in card, f"source or applicability links differ for {label}")
    notes = public["researchNotes"]
    if notes is None:
        require(f"]({RESEARCH_NOTES}" not in card, f"unexpected Research Notes checkpoint for {label}")
    else:
        require(isinstance(notes, str) and notes.startswith(RESEARCH_NOTES)
                and re.fullmatch("[a-z0-9-]+", notes.removeprefix(RESEARCH_NOTES))
                and f"]({notes})" in card, f"Research Notes destination differs for {label}")
    return declarations


def validate(root, records, previous=()):
    cards, exported = _index_cards(root), _public_modules(root)
    bindings = {}
    inventory = {}
    for path, record in records.items():
        _add_bindings(bindings, _declared_ids(record))
        for item in _check_card(root, path, record, cards, exported):
            name, module = item["declaration"], item["module"]
            require(inventory.setdefault(name, module) == module, f"conflicting source module for {name}")
    require(not cards, "missing applicability records for indexed results")
    old_bindings = {}
    for record in previous:
        _add_bindings(old_bindings, _declared_ids(record))
    for identifier, declarations in old_bindings.items():
        current = bindings.get(identifier, set())
        preserved = declarations == current if identifier.startswith("LIB-") else declarations <= current
        require(preserved, f"stable reference was silently removed or repointed: {identifier}")
    return inventory, exported


def render_lean(root, inventory, modules):
    check = _read(root, "scripts/fixtures/PublicTheoremInventory.lean").rstrip()
    vocabulary = ",\n  ".join(json.dumps(module) for module in sorted(modules))
    declarations = ",\n  ".join(f"({json.dumps(name)}, {json.dumps(module)})"
                              for name, module in sorted(inventory.items()))
    return (
        f"{check}\n\nprivate def listedModules : Array String := #[\n  {vocabulary}\n]\n"
        f"\nprivate def listedTheorems : Array (String × String) := #[\n  {declarations}\n]\n"
        "\nrun_cmd checkPublicTheorems listedModules listedTheorems\n"
    )


def _previous_records(root, base):
    if not base:
        return []
    require(re.fullmatch("[0-9a-f]{40}", base), "validation base must be an exact Git commit")
    names = subprocess.check_output(
        ["git", "--no-replace-objects", "ls-tree", "-r", "-z", "--name-only", base, "--", RECORDS],
        cwd=root, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, timeout=30,
    )
    return [json.loads(_git_blob(root, base, path))
            for path in names.decode().split("\0") if path.endswith(".json")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="")
    parser.add_argument("--lean-output", type=Path)
    parser.add_argument("--report", action="store_true", help="emit a JSON correspondence report on stdout")
    parser.add_argument("--research-notes", type=Path, help="check exact checkpoint objects in a local Notes clone")
    parser.add_argument("--source-objects", type=Path, help="offline SHA-256 named files for the public evidence pilot")
    parser.add_argument("--expected-evidence-sha256", help="independently reviewed source pilot digest")
    args = parser.parse_args()
    if (args.source_objects is None) != (args.expected_evidence_sha256 is None):
        parser.error("--source-objects and --expected-evidence-sha256 are required together")
    try:
        records = _load_records(ROOT)
        inventory, modules = validate(ROOT, records, _previous_records(ROOT, args.base))
        report = correspondence(ROOT, records, _index_cards(ROOT), args.research_notes, base=args.base)
        if args.source_objects is not None:
            verify_objects(report["sourceEvidence"], args.source_objects, args.expected_evidence_sha256)
            report["sourceEvidence"]["objectVerification"] = "checked"
        if args.lean_output is not None:
            with args.lean_output.open("x", encoding="utf-8") as output:
                output.write(render_lean(ROOT, inventory, modules))
    except (KeyError, OSError, TypeError, ValueError, RecursionError, subprocess.SubprocessError) as exc:
        sys.exit(f"Public reference check failed: {exc}")
    if args.report:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"Public reference records validated for {len(inventory)} distinct Lean declarations.")


if __name__ == "__main__":
    main()
