# Sources for finite sphere geometry

The [index](../INDEX.md#finite-geometry) records the exported statements. The three modules use the existing Lean and Mathlib pins. No upstream build scripts, model outputs, dependencies or new axioms enter the import graph.

## Riemann-8K

Wei, Zou, Kong and Huang's [Riemann-8K release](https://github.com/waltonfuture/Riemann-8K/tree/28ba748ea796323ebcc55efe7ba6acc5d41ad13a) reports 8,058 demonstrations for 4,782 exercises drawn from 4,139 intermediate theorems. These include continuations and repairs. Verification in a supplied context does not establish that an answer is a standalone proof in this library.

We screened the user prompts of all 8,058 rows in the [pinned training file](https://huggingface.co/datasets/WaltonFuture/Riemann-8K-SFT/tree/847019cf6c9fa077fb42225fb71547b48bc4b92c) for norm, inner product, Gram, orthogonality and tensor statements. The SHA-256 of `train.messages.jsonl` was `0df6543e2bc6038adc3c48a75c7833c5bb9b4e290e53e46ada413e1315cbcd7f`. To locate a target, count lines from one and check the prefix of the JSON `id`. Structured exercises store Lean context in the task input. Other prompts use a Lean code block.

We found no explicit redistribution grant for the solutions in the [dataset card](https://huggingface.co/datasets/WaltonFuture/Riemann-8K-SFT/blob/847019cf6c9fa077fb42225fb71547b48bc4b92c/README.md) or the [referenced formalization](https://github.com/CocoSgt/riemann-hypothesis-lean/tree/7cbf7a0c32fca1badf05931879a37c3f8a2b03b4). Only mathematical targets informed this work. The proofs below were written independently using Mathlib and the local normalization API.

| Line and ID prefix | Target | Local treatment |
| --- | --- | --- |
| 6234 · `0f9f5e9ae8ce` | `inv_norm_smul_mem_sphere` | Express existing nonzero unit norm as membership in the metric sphere. |
| 480 · `38eab676de2a` | `inner_sum_smul` | Use a real weighted Gram expansion on a finite subset. The complex conjugation convention drops out. |
| 2964 · `859163f37e51` | `norm_sum_smul_sq` | Recover the real orthonormal case for arbitrary finite subsets. |
| 7243 · `f3aeeab462b0` | `norm_sum_le_of_gram` | Prove a real mixture energy equality first. Nonnegativity is needed for the square-root bound. |
| 7574 · `09449364fb4b` | `norm_tens` | Derive the norm from the product law on feature inner products. |
| 6068 · `013882e1c9e6` | `norm_sub_tens_sq` | Specialize to real factor spaces, then derive the unit chord and normalization laws. |

The formalization's ultrametric power estimates require a different norm law. Its determinant and operator statements would need separate matrix or spectral interfaces. The selected targets make no claim about the Riemann hypothesis.

## Licensed adaptations and follow-up searches

- [OpenAI, ten-proofs, MetricCodes.lean](https://github.com/openai/ten-proofs/blob/94bc0feb6a9ff12c7d31d6de640a725c9d43d2b6/MetricCodes.lean#L26305-L26322) under [Apache-2.0](https://github.com/openai/ten-proofs/blob/94bc0feb6a9ff12c7d31d6de640a725c9d43d2b6/LICENSE). `unit_chord_sq` adapts `spherical_dist_sq` from a finite Euclidean sphere subtype to explicit norm assumptions in any real inner-product space. The asymptotic code bounds and packing infrastructure are outside this result.
- [Google DeepMind, LEAP, PBAdvanced028](https://github.com/google-deepmind/superhuman/blob/40c1a885f5c9a8fee7fd857fce1d661ceb8210d9/leap/solutions/LEAN-IMO-Bench/Advanced/PBAdvanced028_solution.lean#L407-L433) under [Apache-2.0](https://github.com/google-deepmind/superhuman/blob/40c1a885f5c9a8fee7fd857fce1d661ceb8210d9/LICENSE). `chord_inner_sum_eq_zero_iff` isolates the cancellation of cross terms in the orthocenter proof, removes the planar construction and proves the converse.
- The [DeepSeek-Prover-V2 release tree](https://github.com/deepseek-ai/DeepSeek-Prover-V2/tree/e598a57ea3284997d4a2a168a069fdd5064afbc8) contained no Lean files at that revision. A partial tree search of [OpenAI Math](https://github.com/openai/math/tree/0364b3e06d1c3b91010358658966a9ae79491f15/lean) identified related sphere problems. Comparator statements alone were insufficient evidence for proof reuse.

## Consequences and limits

For a finite sample of `n ≥ 2` unit vectors, let `R` be the norm of their mean. The mean inner product over distinct ordered indices is `(n R² − 1)/(n − 1)`. Mean squared chord over those same pairs is twice one minus this quantity. These summaries encode the same scalar at fixed sample size. They do not determine the nearest-neighbor distribution or any downstream response. A common upper bound `b` on off-diagonal similarities must satisfy `b ≥ −1/(n − 1)`, by `simplex_bound`. This necessary condition does not construct a code in a given dimension.

For a fixed query, distance and inner product rank equal-norm candidates in opposite order. With unequal candidate norms, take the scalar query 1 and candidates 1 and 2. Distance prefers 1 and inner product prefers 2. In particular, averaging unit inputs can move a center off the sphere. For antipodal pairs the sum is zero and every unit center ties. The normalization convention at zero supplies no unit center.
