---
artifact: implementation-plan
revision: 1
acceptance: candidate-review
---

# Proof candidate implementation plan

This plan owns the technical choices for the proof candidate staging step. Behavior and acceptance live in the feature specification; requirements are referenced by ID. `AGENTS.md`, `README.md`, `PUBLIC_CORE.md` and `docs/wiki/Verification.md` stay the authority for the formal core, its public surface and how it is verified.

## Implementation targets and direct path

**Component and consumers.** `scripts/stage_proof_candidate.py` implements PC-FR-001 through PC-FR-010 as one standard-library Python module with a command-line entry point. Its consumer is the `formal-proof` job of the `Lean` workflow, which calls it after the build and the independent validation, uploads the archive when a main run asks to retain it and later attests it in the `attest-proof` job.

**Current and target implementation.** The implementation is Python 3.12 using `argparse`, `gzip`, `hashlib`, `io`, `json`, `re`, `subprocess` and `tarfile`, with the Git command-line client. This is the accepted implementation decision; no port is planned.

**Reuse.** Git itself provides the tree listing, object contents and the cleanliness check, and the standard archive modules provide a deterministic container when the header fields are fixed.

**Direct path and state.** `stage` validates the revision and the cleanliness of the proof scope, lists the revision's tree, reads the source blobs, checks the toolchain and Mathlib pins, adds each compiled module and its sidecars from `.lake/build/lib/lean`, builds the receipt from the collected bytes and only then creates the archive exclusively. Nothing is written before the last step.

**Layer dispositions.**

| Layer | Disposition | Duty |
| --- | --- | --- |
| Revision and cleanliness | Retain | PC-FR-001, PC-FR-002. |
| Source selection and pins | Retain | PC-FR-003 to PC-FR-006. |
| Compiled modules | Retain | PC-FR-007. |
| Receipt and archive | Retain | PC-FR-008, PC-FR-009. |
| Command line | Retain | PC-FR-010. |
| Building, checking, attesting and publishing | Preserve as an external boundary | Owned by `lake`, `scripts/validate_formal.sh` and the `Lean` workflow. |

**Objective and preserved acceptance.** Preserve every requirement. A dirty or mismatched checkout, a non-regular source or a missing compiled module must never produce a bundle, and the archive bytes must depend only on the inputs; any doubt fails closed.

**Unresolved decisions and local discretion.** Local discretion covers helper names and the order of independent checks, which only changes which of several simultaneous defects is reported. Four observations are left to the owner and are recorded rather than changed. First, the archive holds the whole content of every file in memory before it is written, so memory grows with the size of the compiled modules. Second, the observed-version check is a substring test, so a version string that merely mentions the pinned version followed by a comma would pass. Third, the clean-tree check covers the proof scope only, so a change to `README.md` or a workflow other than `lean.yml` does not stop a candidate. Fourth, a compiled module that is newer or older than its source is not detected; the build and the independent validation step before this one are the guard.

## Public interface

Other code relies on these names and formats.

- **Functions and constants.** `stage(root, output, sha, lean_version)`, `input_files(root, sha)`, `FIXED_INPUTS` and `PROOF_SCOPE`. Other names are private.
- **Command line.** `python scripts/stage_proof_candidate.py --source-sha SHA --lean-version TEXT --output PATH`; the outputs and exit codes in PC-FR-010.
- **Bundle format.** The archive, its entry names and the receipt of PC-FR-008 and PC-FR-009, consumed by the attestation and verification jobs.
- **Error text.** The messages quoted in the feature specification, which tests and reviewers match by substring.
- **Change gate.** The `Lean` workflow runs `scripts/test_proof_candidate.py` and `scripts/test_proof_candidate_spec.py`, which holds the specification cases, and checks the specification layout and onboarding record.

## Prior-art decisions

Building a tar archive with fixed metadata is the usual way to get reproducible bundles, and recording a digest of every member in a signed or attested receipt lets a later step verify exactly what was staged. No code is copied. The pinned toolchain and revision rules are this repository's own.
