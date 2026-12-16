# External result: deterministic dynamic dictionary lower bound

Sorrachai Yingchareonthawornchai and Goran Zuzic, [*Constant-Time Dynamic Dictionaries Need Randomness*, arXiv:2612.15100v1](https://arxiv.org/abs/2612.15100v1), 9 December 2026. This is an upstream result, not a promoted local declaration or a new LIB/FRM identifier. Nothing is added to the public Lean import surface.

## Applicable statement

In the [versioned paper, §§1–2 and 6](https://arxiv.org/html/2612.15100v1), the structure is deterministic and exact, starts empty, supports distinct insertions and membership queries, and can hold up to N keys. With O(N) cells and word/key width w = 2 ceil(log₂ N), Theorem 1.1 gives a structure-specific sequence of at most 2N operations that costs Ω(N log log log N) probes. Computation between probes is free; neither arbitrary preprocessing of the empty structure nor allowing lookups to write avoids the bound. Deletion is not needed for the hard sequence. Theorem 1.2 gives a sharper trade-off under a fixed worst-case lookup probe budget: some insert-only sequence forces polynomial average insertion cost.

The proof chooses operations after seeing deterministic memory; for each deterministic implementation the resulting hard sequence is fixed. This is not a common trace that is hard for every implementation. It does not extend unchanged to randomized tables, and is not a guarantee about adaptive clients facing a randomized table. A publicly fixed seed supplies no randomization for an all-sequences guarantee; logging a randomly drawn seed for replay is a separate design decision.

Theorem 1.3 separates short and very long words from the hard regime using headroom log_w(min(N, 2^w/N)); bounded headroom permits constant amortized probes in its stated model. Treat that as a model result, not a claim that very wide words are a single cheap operation on real hardware.

## Formal evidence boundary

[Appendix B](https://arxiv.org/html/2612.15100v1#A2) reports Lean 4.37.0-rc1, Mathlib 31ce06e, cslib 5d861be and cslib-frontier 50d84f40. The release’s arXiv ancillary bundle includes Challenge.lean, Solution.lean and its modules, comparator.json, and the Lake pins. The authors report 17 checked theorems, no `sorry`, standard axioms, leanchecker acceptance and successful comparator checks against the locked challenge (8 definitions and 17 statements). The correspondence table distinguishes finite-parameter statements from asymptotic prose and lists material coverage differences; the verified symmetric word-RAM transfer does not license claiming the asymmetric or space transfers were checked there. No independent replay or import was performed here.

If a future local consumer requires a machine-checkable dependency, first replay the pinned upstream challenge and comparator outside the current library toolchain, capture the exact declaration/axiom and statement-to-paper correspondence, then justify a narrow bridge rather than vendoring the proof or bumping the public dependencies on speculation.

## Experiment filter

- **Exclude as a winning target:** a universal exact deterministic, mutable, linear-space structure promising constant amortized insert and lookup probes in the covered width regime. A finite benchmark cannot rehabilitate that guarantee.
- **Keep as separate lanes:** immutable snapshots and preprocessing, dense bounded ID spaces, or conventional deterministic trees with a relaxed bound. For dense remapping, account for source-key-to-ID translation and its mutation costs; do not move the dictionary out of the cost accounting.
- **Benchmark only where it answers a hardware question:** compare a deterministic baseline with a randomized seeded table and, where appropriate, a snapshot option. Record live capacity, actual key domain and word width, bytes/key, rehash/build cost, and insertion/look-up tails separately. Use recorded seeds for reproduction and multiple independent seeds for variance. Treat any trace stress test as measured behavior, not a lower-bound verification.
- **Do not prune by analogy:** approximate similarity/ANN, associative or KV attention, fixed compiled traces, and numerical model experiments do not satisfy the theorem’s exact dynamic membership assumptions without a separate reduction.

See [the theorem index](../INDEX.md) for locally exported results and [Research Notes](https://github.com/pH34r-pH/research-notes) for experiment-facing claim tracking.
