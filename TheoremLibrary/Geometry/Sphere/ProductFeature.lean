import TheoremLibrary.Geometry.Sphere.Resultant

/-!
# Finite product features

Only the displayed Gram law is required. We neither construct a tensor
space nor assume that the feature map is injective.
-/

namespace TheoremLibrary.Geometry.Sphere

variable {ι : Type*} [Fintype ι] {V : ι → Type*} [∀ i, NormedAddCommGroup (V i)]
  [∀ i, InnerProductSpace ℝ (V i)] {E : Type*} [NormedAddCommGroup E] [InnerProductSpace ℝ E]
  (T : (∀ i, V i) → E)
  (hT : ∀ x y, inner ℝ (T x) (T y) = ∏ i, inner ℝ (x i) (y i))

include hT

theorem productFeature_norm (x : ∀ i, V i) :
    ‖T x‖ = ∏ i, ‖x i‖ := by
  apply (sq_eq_sq₀ (norm_nonneg _) (Finset.prod_nonneg fun _ _ => norm_nonneg _)).mp
  rw [← real_inner_self_eq_norm_sq, hT, ← Finset.prod_pow]
  simp only [real_inner_self_eq_norm_sq]

theorem productFeature_chord_sq (x y : ∀ i, V i) :
    ‖T x - T y‖ ^ 2 = (∏ i, ‖x i‖) ^ 2 - 2 * (∏ i, inner ℝ (x i) (y i)) +
      (∏ i, ‖y i‖) ^ 2 := by
  rw [norm_sub_sq_real, productFeature_norm T hT x, productFeature_norm T hT y, hT]

/-- Unit factors turn the product Gram law into a formula in factor chords alone. -/
theorem productFeature_unit_chord_sq (x y : ∀ i, V i)
    (hx : ∀ i, ‖x i‖ = 1) (hy : ∀ i, ‖y i‖ = 1) :
    ‖T x - T y‖ ^ 2 = 2 * (1 - ∏ i, (1 - ‖x i - y i‖ ^ 2 / 2)) := by
  rw [unit_chord_sq _ _ (by simp [productFeature_norm T hT, hx])
    (by simp [productFeature_norm T hT, hy]), hT]
  have h (i : ι) : 1 - ‖x i - y i‖ ^ 2 / 2 = inner ℝ (x i) (y i) := by
    rw [unit_chord_sq _ _ (hx i) (hy i)]
    ring
  simp only [h]

/-- For nonzero factors, normalization commutes with the feature map even
without an explicit multilinearity hypothesis. -/
theorem productFeature_normalize (x : ∀ i, V i) (hx : ∀ i, x i ≠ 0) :
    normalizeState (T x) = T (fun i => normalizeState (x i)) := by
  have hne : T x ≠ 0 := norm_ne_zero_iff.mp (by
    rw [productFeature_norm T hT]
    exact Finset.prod_ne_zero_iff.mpr fun i _ => norm_ne_zero_iff.mpr (hx i))
  have hunit : ‖T (fun i => normalizeState (x i))‖ = 1 := by
    rw [productFeature_norm T hT]
    exact Finset.prod_eq_one fun i _ => normalizeState_norm _ (hx i)
  have hcross : inner ℝ (normalizeState (T x)) (T (fun i => normalizeState (x i))) = 1 := by
    rw [normalizeState, real_inner_smul_left, hT]
    simp only [inner_normalizeState_self]
    rw [← productFeature_norm T hT x, one_div, inv_mul_cancel₀ (norm_ne_zero_iff.mpr hne)]
  apply sub_eq_zero.mp
  apply norm_eq_zero.mp
  apply sq_eq_zero_iff.mp
  rw [unit_chord_sq _ _ (normalizeState_norm _ hne) hunit, hcross]
  ring

end TheoremLibrary.Geometry.Sphere
