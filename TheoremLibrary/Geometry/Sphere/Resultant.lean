import TheoremLibrary.Geometry.Sphere.Chord

/-!
# Finite Gram forms and dispersion

The sums are indexed by observations, so repeated vectors retain their multiplicities.
These are exact finite identities. No distributional or independence assumption is used.
-/

namespace TheoremLibrary.Geometry.Sphere

variable {E F ι : Type*} [NormedAddCommGroup E] [InnerProductSpace ℝ E]
  [NormedAddCommGroup F] [InnerProductSpace ℝ F]

theorem weighted_sum_norm_sq (s : Finset ι) (x : ι → E) (a : ι → ℝ) :
    ‖∑ i ∈ s, a i • x i‖ ^ 2 =
      ∑ i ∈ s, ∑ j ∈ s, a i * a j * inner ℝ (x i) (x j) := by
  rw [← real_inner_self_eq_norm_sq, sum_inner]
  simp only [inner_sum, real_inner_smul_left, real_inner_smul_right, mul_assoc, mul_left_comm]

theorem orthonormal_sum_norm_sq (s : Finset ι) (x : ι → E) (h : Orthonormal ℝ x) (a : ι → ℝ) :
    ‖∑ i ∈ s, a i • x i‖ ^ 2 = ∑ i ∈ s, a i ^ 2 := by
  rw [← real_inner_self_eq_norm_sq, sum_inner]
  refine Finset.sum_congr rfl fun i hi => ?_
  rw [real_inner_smul_left, h.inner_right_sum a hi, sq]

/-- A finite linear relation between Gram matrices transfers to every quadratic form. -/
theorem gram_mixture_energy {κ : Type*} (s : Finset ι) (t : Finset κ)
    (x : ι → E) (y : κ → ι → F) (c : κ → ℝ)
    (h : ∀ i ∈ s, ∀ j ∈ s, inner ℝ (x i) (x j) =
      ∑ k ∈ t, c k * inner ℝ (y k i) (y k j)) (a : ι → ℝ) :
    ‖∑ i ∈ s, a i • x i‖ ^ 2 = ∑ k ∈ t, c k * ‖∑ i ∈ s, a i • y k i‖ ^ 2 := by
  simp only [weighted_sum_norm_sq, Finset.mul_sum]
  rw [Finset.sum_comm (s := t)]
  refine Finset.sum_congr rfl fun i hi => ?_
  rw [Finset.sum_comm (s := t)]
  refine Finset.sum_congr rfl fun j hj => ?_
  rw [h i hi j hj, Finset.mul_sum]
  exact Finset.sum_congr rfl fun k _ => by ring

/-- A nonnegative Gram mixture bounds a resultant by the scaled component lengths. -/
theorem gram_mixture_bound {κ : Type*} (s : Finset ι) (t : Finset κ)
    (x : ι → E) (y : κ → ι → F) (c : κ → ℝ) (hc : ∀ k ∈ t, 0 ≤ c k)
    (h : ∀ i ∈ s, ∀ j ∈ s, inner ℝ (x i) (x j) =
      ∑ k ∈ t, c k * inner ℝ (y k i) (y k j)) (a : ι → ℝ) :
    ‖∑ i ∈ s, a i • x i‖ ≤ ∑ k ∈ t, Real.sqrt (c k) * ‖∑ i ∈ s, a i • y k i‖ := by
  have hn (k : κ) (_ : k ∈ t) : 0 ≤ Real.sqrt (c k) * ‖∑ i ∈ s, a i • y k i‖ :=
    mul_nonneg (Real.sqrt_nonneg _) (norm_nonneg _)
  rw [← sq_le_sq₀ (norm_nonneg _) (Finset.sum_nonneg hn), gram_mixture_energy s t x y c h a]
  refine le_trans (le_of_eq ?_) (Finset.sum_sq_le_sq_sum_of_nonneg hn)
  exact Finset.sum_congr rfl fun k hk => by rw [mul_pow, Real.sq_sqrt (hc k hk)]

/-- Entrywise Gram error controls squared resultant error for signed weights. -/
theorem gram_error_bound (s : Finset ι) (x : ι → E) (y : ι → F) (a : ι → ℝ) (ε : ℝ)
    (h : ∀ i ∈ s, ∀ j ∈ s, |inner ℝ (x i) (x j) - inner ℝ (y i) (y j)| ≤ ε) :
    |‖∑ i ∈ s, a i • x i‖ ^ 2 - ‖∑ i ∈ s, a i • y i‖ ^ 2| ≤
      (∑ i ∈ s, |a i|) ^ 2 * ε := by
  rw [weighted_sum_norm_sq, weighted_sum_norm_sq, ← Finset.sum_sub_distrib, sq,
    Finset.sum_mul_sum, Finset.sum_mul]
  refine (Finset.abs_sum_le_sum_abs _ _).trans (Finset.sum_le_sum fun i hi => ?_)
  rw [← Finset.sum_sub_distrib, Finset.sum_mul]
  refine (Finset.abs_sum_le_sum_abs _ _).trans (Finset.sum_le_sum fun j hj => ?_)
  rw [← mul_sub, abs_mul, abs_mul]
  exact mul_le_mul_of_nonneg_left (h i hi j hj) (mul_nonneg (abs_nonneg _) (abs_nonneg _))

/-- Equal Gram entries determine every weighted resultant length, even in different spaces. -/
theorem norm_sum_eq_of_gram_eq (s : Finset ι) (x : ι → E) (y : ι → F)
    (h : ∀ i ∈ s, ∀ j ∈ s, inner ℝ (x i) (x j) = inner ℝ (y i) (y j)) (a : ι → ℝ) :
    ‖∑ i ∈ s, a i • x i‖ = ‖∑ i ∈ s, a i • y i‖ := by
  rw [← sq_eq_sq₀ (norm_nonneg _) (norm_nonneg _), weighted_sum_norm_sq, weighted_sum_norm_sq]
  exact Finset.sum_congr rfl fun i hi => Finset.sum_congr rfl fun j hj => by rw [h i hi j hj]

theorem resultant_sq (s : Finset ι) (x : ι → E) :
    ‖∑ i ∈ s, x i‖ ^ 2 = ∑ i ∈ s, ∑ j ∈ s, inner ℝ (x i) (x j) := by
  simpa using weighted_sum_norm_sq s x (fun _ => 1)

/-- The diagonal contributes exactly one per observation. -/
theorem offDiagonal_inner_sum [DecidableEq ι] (s : Finset ι) (x : ι → E)
    (h : ∀ i ∈ s, ‖x i‖ = 1) :
    (∑ i ∈ s, ∑ j ∈ s.erase i, inner ℝ (x i) (x j)) = ‖∑ i ∈ s, x i‖ ^ 2 - s.card := by
  rw [resultant_sq, eq_sub_iff_add_eq]
  calc
    _ = ∑ i ∈ s, ((∑ j ∈ s.erase i, inner ℝ (x i) (x j)) + 1) := by
      simp [Finset.sum_add_distrib]
    _ = _ := by
      refine Finset.sum_congr rfl fun i hi => ?_
      simpa [real_inner_self_eq_norm_sq, h i hi] using
        Finset.sum_erase_add _ (fun j => inner ℝ (x i) (x j)) hi

/-- A uniform upper bound on off-diagonal similarities must clear the simplex bound. -/
theorem simplex_bound [DecidableEq ι] (s : Finset ι) (x : ι → E)
    (h : ∀ i ∈ s, ‖x i‖ = 1) (b : ℝ)
    (hb : ∀ i ∈ s, ∀ j ∈ s, j ≠ i → inner ℝ (x i) (x j) ≤ b) :
    0 ≤ (s.card : ℝ) + s.card * (s.card - 1 : ℝ) * b := by
  have hu : (∑ i ∈ s, ∑ j ∈ s.erase i, inner ℝ (x i) (x j)) ≤
      ∑ _i ∈ s, ((s.card : ℝ) - 1) * b := by
    refine Finset.sum_le_sum fun i hi => ?_
    have he := Finset.sum_le_sum (s := s.erase i) (f := fun j => inner ℝ (x i) (x j))
      (g := fun _ => b) fun j hj => hb i hi j (Finset.mem_erase.mp hj).2 (Finset.mem_erase.mp hj).1
    simpa [Finset.card_erase_of_mem hi, Nat.cast_sub (Finset.card_pos.mpr ⟨i, hi⟩)] using he
  rw [offDiagonal_inner_sum s x h, Finset.sum_const, nsmul_eq_mul] at hu
  linarith [sq_nonneg ‖∑ i ∈ s, x i‖]

/-- Ordered pairs, including the zero diagonal. The empty sample is allowed. -/
theorem sum_chord_sq (s : Finset ι) (x : ι → E) (h : ∀ i ∈ s, ‖x i‖ = 1) :
    (∑ i ∈ s, ∑ j ∈ s, ‖x i - x j‖ ^ 2) =
      2 * ((s.card : ℝ) ^ 2 - ‖∑ i ∈ s, x i‖ ^ 2) := by
  rw [resultant_sq]
  calc
    _ = ∑ i ∈ s, ∑ j ∈ s, 2 * (1 - inner ℝ (x i) (x j)) :=
      Finset.sum_congr rfl fun i hi => Finset.sum_congr rfl fun j hj =>
        unit_chord_sq _ _ (h i hi) (h j hj)
    _ = _ := by simp [← Finset.mul_sum, Finset.sum_sub_distrib, sq]

/-- Exact objective at an arbitrary center. Its norm matters for assignments. -/
theorem unit_distortion (s : Finset ι) (x : ι → E) (h : ∀ i ∈ s, ‖x i‖ = 1) (c : E) :
    (∑ i ∈ s, ‖x i - c‖ ^ 2) =
      s.card * (1 + ‖c‖ ^ 2) - 2 * inner ℝ (∑ i ∈ s, x i) c := by
  rw [sum_inner, Finset.mul_sum, ← nsmul_eq_mul, ← Finset.sum_const, ← Finset.sum_sub_distrib]
  refine Finset.sum_congr rfl fun i hi => ?_
  rw [norm_sub_sq_real, h i hi]
  ring

theorem inner_normalizeState_self (x : E) :
    inner ℝ x (normalizeState x) = ‖x‖ := by
  by_cases hx : x = 0
  · simp [hx]
  rw [normalizeState, real_inner_smul_right, real_inner_self_eq_norm_sq, sq, ← mul_assoc,
    one_div, inv_mul_cancel₀ (norm_ne_zero_iff.mpr hx), one_mul]

/-- A nonzero resultant gives a unit center minimizing the sum of squared chords. -/
theorem normalized_sum_minimizes (s : Finset ι) (x : ι → E) (h : ∀ i ∈ s, ‖x i‖ = 1)
    (hs : ∑ i ∈ s, x i ≠ 0) (c : E) (hc : ‖c‖ = 1) :
    (∑ i ∈ s, ‖x i - normalizeState (∑ j ∈ s, x j)‖ ^ 2) ≤
      ∑ i ∈ s, ‖x i - c‖ ^ 2 := by
  rw [unit_distortion s x h, unit_distortion s x h, normalizeState_norm _ hs, hc,
    inner_normalizeState_self]
  have hb := real_inner_le_norm (∑ i ∈ s, x i) c
  rw [hc, mul_one] at hb
  linarith

/-- At zero resultant every unit center ties, even though normalization returns zero. -/
theorem unit_distortion_of_sum_zero (s : Finset ι) (x : ι → E) (h : ∀ i ∈ s, ‖x i‖ = 1)
    (hs : ∑ i ∈ s, x i = 0) (c : E) (hc : ‖c‖ = 1) :
    (∑ i ∈ s, ‖x i - c‖ ^ 2) = 2 * s.card := by
  rw [unit_distortion s x h, hs, hc, inner_zero_left]
  ring

end TheoremLibrary.Geometry.Sphere
