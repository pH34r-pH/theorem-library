# Theorem Library architecture and first use

**Does normalization preserve a perturbation?** For the exact map that divides a nonzero vector by its length, the answer depends on both the direction of the perturbation and the length of the input. Follow one result from its public name to the Lean statement, then choose the level of verification you need.

## Read a theorem without installing Lean

Open [the theorem index](../INDEX.md#hypersphere-normalization) at **LIB-SPH-002 / FRM-000020**. These identifiers refer to the same result family. The [applicability record](applicability/frm-000020.json) connects the names to declarations, source hashes and the assumptions under `formalScope`.

Consider the point `x = (2, 0)` in the Euclidean plane. The derivative describes the first-order change in the normalized output as we perturb `x`. The point is nonzero and its length is 2.

| Input perturbation | Why it qualifies | Derivative applied to it |
| --- | --- | --- |
| `(1, 0)` | Parallel to `x` | `(0, 0)` |
| `(0, 1)` | Orthogonal to `x` | `(0, 1/2)` |
| `(1, 1)` | Sum of the first two perturbations | `(0, 1/2)` by linearity |

In [Anisotropy.lean](../TheoremLibrary/Geometry/Sphere/Anisotropy.lean), find `fderiv_normalization_eq_scaled_tangent_projector`. It identifies the derivative as projection onto the tangent space followed by scaling by the reciprocal length. [Normalization.lean](../TheoremLibrary/Geometry/Sphere/Normalization.lean) supplies the derivative and its action on radial and tangent vectors.

**Why did the tangent vector shrink?** The shorter lemma `fderiv_normalization_tangent_of_norm_eq_one` assumes `‖x‖ = 1`. That premise fails here. At `x = (1, 0)` the same tangent vector would be preserved to first order. At zero the nonzero premise fails too.

## How the Lean modules depend on one another

The diagram shows every direct import between the nine [sphere modules](../TheoremLibrary/Geometry/Sphere/). An arrow points from a dependency to the module that imports it. External Mathlib imports are omitted.

```mermaid
flowchart TD
    P["Projection"]
    D["NormDerivative"] --> N["Normalization"]
    N --> A["Anisotropy"]
    A --> R["RadialMemory"]
    A --> S["NormalizationSpectrum"]
    A --> L["ScaleInvariantLoss"]
    S --> C["NormalizationComposition"]
    S --> G["NormalizationGradient"]
    L --> G
```

[Projection](../TheoremLibrary/Geometry/Sphere/Projection.lean) stands alone in this graph. It proves projection identities used by the [mutation fixture](../Mutate.lean). [TheoremLibrary.lean](../TheoremLibrary.lean) imports all nine modules, so consumers can use one public import. The [module inventory](../PUBLIC_CORE.md) describes each export.

- For a question about losing positive scale, start with [RadialMemory](../TheoremLibrary/Geometry/Sphere/RadialMemory.lean).
- For the rank or kernel, follow [NormalizationSpectrum](../TheoremLibrary/Geometry/Sphere/NormalizationSpectrum.lean). If a learned function produces the vector, check [NormalizationComposition](../TheoremLibrary/Geometry/Sphere/NormalizationComposition.lean) before extending the conclusion to the input of that function.
- For loss sensitivity and gradients, follow [ScaleInvariantLoss](../TheoremLibrary/Geometry/Sphere/ScaleInvariantLoss.lean) into [NormalizationGradient](../TheoremLibrary/Geometry/Sphere/NormalizationGradient.lean).

## Verify names and source records

Use Python 3.12 and Git from the root of a clone with full history. These offline checks require no Lean installation.

```sh
python scripts/validate_public_references.py
python scripts/validate_public_references.py --report
```

The first command reports how many distinct Lean declarations the records cover. In the JSON report, find `results` → `FRM-000020`. Compare `aliases`, `proofSource` and `formalScope` with the files above. The [source comparisons](source-correspondence.json) record the reviewer's assessment. The report marks `kernelVerification` as `separate`.

To verify the [Research Notes checkpoint](https://github.com/pH34r-pH/research-notes/blob/main/reference/formal-methods/checkpoints.md#lib-sph-002--frm-000020--normalization-derivative-anisotropy), place a full clone of [Research Notes](https://github.com/pH34r-pH/research-notes) beside this repository and run the optional check.

```sh
python scripts/validate_public_references.py --report --research-notes ../research-notes
```

Expect `checkpointVerification` to change from `not-requested` to `checked`. The [checker](../scripts/source_correspondence.py) reads pinned Git objects and compares linked proof bytes. If a pinned object is missing, check the clone path and history depth in both repositories. The Lean build itself has no Research Notes dependency.

### Review a changed formal environment

Since version 2 the [comparison file](source-correspondence.json) keeps the
existing statement and source digest for each record. It also binds each
comparison to the Lean toolchain, Lake configuration and dependency lock.
The checker normalizes CRLF to LF before hashing those three files. It
checks each file, their combined digest and every comparison's environment
reference. The version 1 report exposes that digest as
`formalEnvironmentSha256` at both the report and result levels.

If the environment changes, retain the old revision. Review the affected
statements and source mappings against the changed inputs. Update the
reviewed bindings together and repeat the public reference and formal
checks. Refreshing just the top-level digest leaves stale comparisons.
The initial migration retains existing findings. It records no additional
proof, reviewer decision or empirical measurement.

### Read the source evidence pilot

The version 3 [comparison file](source-correspondence.json) adds source
observations. The existing report exposes them under `sourceEvidence`.
Only the original applicability records feed the Lean inventory.
`FRM-000020` is the control. Its entry cites a
[project CI run](https://github.com/pH34r-pH/theorem-library/actions/runs/51947302717/job/160611048788)
at the reviewed revision. Running the report performs no kernel replay.

| Inspected source | Attributed check | Limit |
| --- | --- | --- |
| [Family 382](https://github.com/openai/math/blob/0a7d702ba75db81ba09de7600adeefcd637588c1/lean/docs/382.md) | [Schanuel checks](https://math.mit.edu/~drew/schanuel/) | The Comparator result and the incomplete supplementary whole-build replay have separate entries. |
| [Family 383](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/lean/docs/383.md) | [abc checks](https://math.mit.edu/~drew/abc/) | The inspected target is the integer statement. No runtime claim follows. |
| [Family 384](https://github.com/openai/math/blob/0a7d702ba75db81ba09de7600adeefcd637588c1/lean/docs/384.md) | [ERH checks](https://math.mit.edu/~drew/erh/) | Only the named target and file range enter this pilot. |
| [Alpöge statement bundle](https://alpo.ge/statements_only.tar.gz) linked from the [release history](https://github.com/openai/math/blob/25d68c071b4859f800ddbe07a3d51f37830104d2/history.md) | None claimed | One named member was inspected. Proof availability and equivalence remain open. |

Each entry pins the statement context, reported check scope and
unresolved questions. The external checks belong to Andrew Sutherland
at MIT. Project checks, attributed checks and unperformed work have
distinct lists. A cited result or explanation cannot add a declaration,
approve a proof or qualify a study.

For offline byte verification, obtain the reviewed pilot SHA-256 from
independent control. In an ordinary local directory, name each approved
file by its lowercase hex SHA-256. For each external challenge include
the five source files from its exact Git revision, the cited report HTML
and the three listed checker inputs. Include the exact statement tarball.
Hash each full response body without rewriting line endings. The statement
range digest covers the indicated lines including their stored endings.

```sh
python scripts/validate_public_references.py --report --base "$review_base" \
  --source-objects "$objects" --expected-evidence-sha256 "$reviewed_pilot_pin"
```

On success `objectVerification` is `checked`. Without those two options
it is `not-requested`. The command does no downloading. A missing or
altered object, statement inventory mismatch or changed declaration
blocks the verified report. Checking bytes does not authenticate a
publisher or reproduce a third-party result.

To update one source, append a new observation whose `supersedes`
is the last observation digest for that source. Recheck its statement,
assumptions, definitions, environment and check references. Supply new
review and check pins and revisit only relations that depend on changed
subjects. Append an updated relation with the same ID, kind and endpoints.
Set its `supersedes` to the previous `relationSha256` and update its subject
pins. A new kind needs its own ID. The report shows current entries and
prior digests. The comparison against `--base` preserves both histories.
Without a base, validation checks the two latest committed versions of
the file on the first-parent path when available. Use the exact trusted
base for integration checks.

Analogy and shared machinery carry no implication. Cited specializations
or paper implications require mappings of hypotheses, definitions and
domains. Unmapped conditions remain open obligations. A formal dependency
needs retained declaration-level evidence. A module import alone is
insufficient. No relation is composed automatically. For a downstream
package, retain the report digest, source revision and the scoped
`sourceEvidence` projection as reviewed members. Compiler verification
covers the package bytes. The applicable proof checks remain separate.

## Build and use the public import

Use Bash, Git, Python 3, Lake and the Lean version in [lean-toolchain](../lean-toolchain). Initial setup needs network access for the [locked dependencies](../lake-manifest.json) and Mathlib cache. Run from the repository root.

```sh
bash scripts/bootstrap_mathlib.sh
lake build TheoremLibrary
```

Once the build succeeds, open a scratch Lean file in this Lake project and ask Lean for the types of the two declarations.

```lean
import TheoremLibrary

open TheoremLibrary.Geometry.Sphere

#check fderiv_normalization_eq_scaled_tangent_projector
#check fderiv_normalization_tangent_of_norm_eq_one
```

Run `lake env lean Example.lean` if you saved it as `Example.lean` at the root. Look for the nonzero hypothesis on the first declaration and the unit-length and orthogonality hypotheses on the second. If bootstrap reports a version mismatch, compare `lake env lean --version` against the checked-in toolchain before changing any dependency.

For the [full verification procedure](wiki/Verification.md#validation-scripts), run `bash scripts/validate_formal.sh`. It checks public names against compiled theorems, runs Lean's independent checker, checks the fixtures and audits axioms. The [applicability record](applicability/frm-000020.json) still says `unmeasured`. A study using a cutoff, mask or different norm needs its own operator and population evidence.

When citing a result, include the stable ID, qualified declaration and proof revision. The [namespace rules](../NAMESPACE.md) explain how to follow renamed declarations.
