"""Read optional, independently pinned public evidence objects without executing them."""

import gzip
import hashlib
import io
import json
import re
import tarfile
import zlib
from pathlib import Path

from validate_applicability import require


MAX_BYTES = 2_000_000


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _read(root, pin):
    require(isinstance(pin, str) and re.fullmatch(r"[a-f0-9]{64}", pin), "invalid object digest")
    path = root / pin
    require(path.is_file() and not path.is_symlink(), f"missing ordinary source object {pin}")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES and _digest(data) == pin, f"source object mismatch {pin}")
    return data


def _object(pairs):
    record = dict(pairs)
    require(len(record) == len(pairs), "duplicate field in inspected source object")
    return record


def _json(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=_object)


def _bundle(root, source):
    # Inspect a single named member in memory. Never write or run its contents.
    raw = _read(root, source["archiveSha256"])
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        payload = stream.read(MAX_BYTES + 1)
    require(len(payload) <= MAX_BYTES, "statement bundle exceeds inspection limit")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:") as archive:
        entries = [entry for entry in archive if entry.name == source["member"]]
        require(len(entries) == 1 and entries[0].isreg() and not entries[0].issparse()
                and 0 < entries[0].size <= MAX_BYTES, "expected one regular statement member")
        with archive.extractfile(entries[0]) as stream:
            require(_digest(stream.read(MAX_BYTES + 1)) == source["memberSha256"], "statement member mismatch")


def _challenge(root, source):
    prefix = "lean/ComparatorChallenges/" + source["challenge"]
    files = {path: _read(root, pin) for path, pin in source["files"].items()}
    config = _json(files[prefix + ".json"])
    require(config["challenge_module"] == "ComparatorChallenges." + source["challenge"]
            and config["solution_module"] == source["solutionModule"]
            and isinstance(config["theorem_names"], list)
            and source["declaration"] in config["theorem_names"],
            "declaration or module differs from the inspected Comparator target")
    start, end = source["lines"]
    lines = files[prefix + ".lean"].splitlines(keepends=True)
    scope = files[f"lean/docs/{source['family']}.md"].decode()
    locator = f"../ComparatorChallenges/{source['challenge']}.lean#L{start}-L{end}"
    require(end <= len(lines) and _digest(b"".join(lines[start - 1:end])) == source["rangeSha256"]
            and locator in scope, "statement locator or range differs from scope document")
    packages = _json(files["lean/lake-manifest.json"])["packages"]
    require([p["rev"] for p in packages if p["name"] == "mathlib"] == [source["mathlib"]]
            and files["lean/lean-toolchain"].decode().strip() == source["toolchain"],
            "inspected toolchain or dependency lock differs")
    return config


def _reported_check(root, source, check, config):
    reference = check["evidence"]
    page = _read(root, reference["reportSha256"]).decode()
    name, revision = source["challenge"], source["revision"]
    statement = f"lean/ComparatorChallenges/{name}.lean"
    require(f"github.com/openai/math/blob/{revision}/{statement}" in page,
            "checker report refers to different challenge bytes")
    inputs = {path: _read(root, pin) for path, pin in reference["inputs"].items()}
    require(all(path in page for path in inputs), "missing checker report references")
    checker = _json(inputs[f"logs/{name}.comparator.json"])
    require(all(config[key] == checker[key] for key in ("challenge_module", "solution_module"))
            and isinstance(checker["theorem_names"], list)
            and source["declaration"] in checker["theorem_names"], "checker target mismatch")
    inventory = inputs["logs/challenge-files.sha256"].decode().splitlines()
    matches = [line.split() for line in inventory if line.split() and
               Path(line.split()[-1]).name == name + ".lean"]
    require(len(matches) == 1 and len(matches[0]) == 2 and matches[0][0] == source["files"][statement],
            "checker statement inventory differs")


def verify_objects(report, directory, expected_sha256):
    """Match referenced public bytes to the reviewed metadata. Never infer a proof result."""
    require(expected_sha256 == report["sourceDocumentSha256"], "source pilot differs from trusted digest")
    require(directory.is_dir() and not directory.is_symlink(), "expected an ordinary public evidence directory")
    try:
        for observation in report["observations"].values():
            if observation["origin"] == "local":
                continue
            source = observation["inspected"]
            if source["kind"] == "statement-only":
                _bundle(directory, source)
                continue
            config = _challenge(directory, source)
            for check in observation["attributedChecks"]:
                _reported_check(directory, source, check, config)
    except (EOFError, KeyError, IndexError, TypeError, tarfile.TarError, zlib.error) as exc:
        raise ValueError("malformed public source evidence object") from exc
