---
schema_version: 1
document_id: theorem-library/proof-candidate
role: feature
feature_id: proof-candidate
revision: 1
target_status: mature-complete-product
approval_status: proposed
artifact_acceptance: candidate-review
delivery_status: designed-only
delivery_evidence: []
qualifiers: [living-spec-paradigm, brownfield-characterized]
---

# Proof candidate: the exact bundle of a checked proof build

This feature characterizes the step that bundles the exact proof sources and compiled public modules of a checked build into one reproducible archive with a receipt. It describes `scripts/stage_proof_candidate.py` as it behaves today, including its error messages, which workflows and reviewers match by text. Examples use invented sources, versions and bytes.

## Product description

A formal result is only as trustworthy as the link between the proof text and the compiled modules that were checked. After the library has been built and independently checked, the workflow stages a proof candidate: the pinned sources, the pinned toolchain and dependency identities, and the compiled public modules, all from one exact revision, in an archive whose bytes depend only on its content. A receipt inside the archive records the revision, the toolchain, the observed Lean version, the Mathlib revision and the SHA-256 of every bundled file, so a later step can attest or verify the bundle without rebuilding.

The step reads the Git objects of the named revision, the compiled files under `.lake/build/lib/lean` and one command-line version string. It refuses anything that does not fit exactly, and it creates the output file only when everything fits. It does not build or check the proofs, run Lean, publish or attest the bundle.

## Actors and acceptance scenarios

| Story | Actor and outcome | Independent acceptance scenarios |
| --- | --- | --- |
| PC-US1 | The workflow bundles a checked build | AS1: the bundle contains the pinned sources, the compiled public modules and a receipt. AS2: two runs on the same inputs give byte-identical archives. |
| PC-US2 | A reviewer trusts the bundle's identity | AS1: the bundle is built from the committed revision and a clean tree. AS2: the observed Lean version and the Mathlib revision match the pins. AS3: every bundled file's digest is in the receipt. |
| PC-US3 | An operator is stopped early on a bad input | AS1: a missing compiled module, a non-regular source or a mismatched version is refused before any output exists. AS2: an existing output file is never overwritten. |

## Functional requirements

| ID | Required observable behavior |
| --- | --- |
| PC-FR-001 | The source revision must be 40 lowercase hexadecimal digits and equal the checked-out `HEAD`, otherwise `proof candidate source must match the full checked-out revision`. An abbreviation, an upper-case or longer value, a branch name and another commit are all refused. |
| PC-FR-002 | The proof scope is the twelve fixed inputs (`LICENSE`, `NOTICE`, `INDEX.md`, `PUBLIC_CORE.md`, `TheoremLibrary.lean`, `lean-toolchain`, `lakefile.lean`, `lake-manifest.json`, `Mutate.lean`, `reports/mutation-upstream-fixture.json`, `scripts/fixtures/ApplicabilityBoundary.lean` and `scripts/fixtures/PublicTheoremInventory.lean`) and everything under `TheoremLibrary/`, `docs/applicability/`, `scripts/` and `.github/workflows/lean.yml`. A staged or unstaged change, or an untracked file that is not ignored, inside that scope is refused with `proof candidate requires clean proof source inputs:` and the Git status lines on the following lines. Changes outside the scope do not matter. |
| PC-FR-003 | The source files bundled are the twelve fixed inputs and, from the revision's Git tree, every file under `TheoremLibrary/` or `docs/applicability/` whose name ends in `.lean` or `.json`, at any depth. Other files in those directories and every other file are not bundled. Content comes from the Git objects, not the working tree. A missing fixed input is `missing required proof source inputs`. |
| PC-FR-004 | Every bundled source must be a regular Git blob, with or without the executable bit, otherwise `proof input must be a regular Git blob: <name>`, so a symbolic link or submodule in the proof scope is refused. |
| PC-FR-005 | The `lean-toolchain` content, with surrounding whitespace removed, must start `leanprover/lean4:v` and the observed Lean version must contain `version <pinned version>,` (including the comma) anywhere in its text, otherwise `observed Lean version does not match the source pin`. |
| PC-FR-006 | The Lake manifest must list exactly one package named `mathlib` and its `rev` must be 40 lowercase hexadecimal digits, otherwise `expected an exact Mathlib revision in the pinned Lake manifest`. Other packages are ignored. |
| PC-FR-007 | For `TheoremLibrary.lean` and every bundled `TheoremLibrary/**/*.lean` source, the compiled file `.lake/build/lib/lean/<module>.olean` must be a non-empty regular file that is not a symbolic link, otherwise `missing compiled proof module: <module>.olean`. The bundle also takes the `<module>.olean.private` and `<module>.olean.server` files beside it when they are regular files that are not links. No other compiled file is bundled, and a source that is not a module (such as a JSON file) has none. |
| PC-FR-008 | The receipt `proof-receipt.json` is a JSON object with, in order, `schema_version` 1, `source_revision`, `lean_toolchain` (the pin text without whitespace), `lean_version` (the observed text exactly as given to the function), `mathlib_revision` and `files_sha256`, which maps each bundled path to the SHA-256 of its bytes in sorted path order. Sources are named `source/<path>` and compiled files `lib/lean/<module>.olean` with any sidecar suffix. The receipt is written with two-space indentation and a final newline, and is not listed in its own `files_sha256`. |
| PC-FR-009 | The output is a gzip-compressed tar archive holding the receipt and every file in `files_sha256` and nothing else. Entries are sorted by name, regular files with zero modification time, user and group identifiers and empty names, and the gzip header has a zero time and no file name, so the same inputs give byte-identical archives. The output is created exclusively: an existing file is an error and is left unchanged, and no output exists when any earlier check refuses. |
| PC-FR-010 | The command takes `--source-sha`, `--lean-version` and `--output`. It strips surrounding whitespace from the version, stages the bundle and prints nothing on success. A refusal, an operating-system error or a failed Git command prints `Proof candidate rejected: <message>` on the error stream and exits 1. A missing argument is a usage error with exit status 2. |

## Success criteria

| ID | Observable measure |
| --- | --- |
| PC-SC-001 | Every independent case in the proof-candidate test contract passes. |

## Boundaries

The feature does not build the library, run Lean, check the proofs or audit axioms, does not decide that a bundle may be published, retained or attested, and does not read or write anything outside the Git repository and the output path. The Lean sources, the formal validation scripts and the workflow that calls it are specified by their own documentation and tests.
