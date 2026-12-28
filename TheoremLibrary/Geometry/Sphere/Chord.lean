import TheoremLibrary.Geometry.Sphere.RadialMemory
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

/-!
# Finite changes of normalized states

The unit chord calculation adapts OpenAI's MetricCodes.spherical_dist_sq.
The sum/difference calculation generalizes the equal-radius step in Google
DeepMind LEAP's PBAdvanced028. Both have been changed for arbitrary real
inner-product spaces. See NOTICE and docs/proof-sources.md for provenance.
-/

namespace TheoremLibrary.Geometry.Sphere

variable {E : Type*} [NormedAddCommGroup E] [InnerProductSpace ℝ E]

theorem normalizeState_mem_sphere (x : E) (hx : x ≠ 0) :
    normalizeState x ∈ Metric.sphere (0 : E) 1 := by
  simpa [Metric.mem_sphere] using normalizeState_norm x hx

theorem unit_chord_sq (u v : E) (hu : ‖u‖ = 1) (hv : ‖v‖ = 1) :
    ‖u - v‖ ^ 2 = 2 * (1 - inner ℝ u v) := by
  rw [norm_sub_sq_real, hu, hv]
  ring

/-- An exact margin conversion, including the threshold itself. -/
theorem unit_inner_le_iff_chord_sq (u v : E) (hu : ‖u‖ = 1) (hv : ‖v‖ = 1) (s : ℝ) :
    inner ℝ u v ≤ s ↔ 2 * (1 - s) ≤ ‖u - v‖ ^ 2 := by
  rw [unit_chord_sq u v hu hv]
  constructor <;> intro h <;> linarith

/-- Only the candidates must have equal norm. The query can even be zero. -/
theorem chord_le_iff_inner_le (q u v : E) (h : ‖u‖ = ‖v‖) :
    ‖q - u‖ ≤ ‖q - v‖ ↔ inner ℝ q v ≤ inner ℝ q u := by
  rw [← sq_le_sq₀ (norm_nonneg _) (norm_nonneg _), norm_sub_sq_real, norm_sub_sq_real, h]
  constructor <;> intro h' <;> linarith

/-- The chord is tangent at the midpoint direction when the midpoint is nonzero. -/
theorem chord_inner_sum_eq_zero_iff (u v : E) :
    inner ℝ (u - v) (u + v) = 0 ↔ ‖u‖ = ‖v‖ := by
  rw [inner_sub_left, inner_add_right, inner_add_right, real_inner_comm v u,
    real_inner_self_eq_norm_sq, real_inner_self_eq_norm_sq,
    ← sq_eq_sq₀ (norm_nonneg u) (norm_nonneg v)]
  constructor <;> intro h <;> linarith

theorem inner_eq_radii_mul_normalized (x y : E) (hx : x ≠ 0) (hy : y ≠ 0) :
    inner ℝ x y = ‖x‖ * ‖y‖ * inner ℝ (normalizeState x) (normalizeState y) := by
  calc
    _ = inner ℝ (‖x‖ • normalizeState x) (‖y‖ • normalizeState y) := by
      rw [radius_times_normalize x hx, radius_times_normalize y hy]
    _ = _ := by rw [real_inner_smul_left, real_inner_smul_right]; ring

/-- A finite displacement splits into radial and radius-weighted chord terms. -/
theorem polar_chord_sq (x y : E) (hx : x ≠ 0) (hy : y ≠ 0) :
    ‖x - y‖ ^ 2 = (‖x‖ - ‖y‖) ^ 2 +
      ‖x‖ * ‖y‖ * ‖normalizeState x - normalizeState y‖ ^ 2 := by
  rw [unit_chord_sq _ _ (normalizeState_norm x hx) (normalizeState_norm y hy),
    norm_sub_sq_real, inner_eq_radii_mul_normalized x y hx hy]
  ring

/-- Sharp uniform bound on the exterior of an open ball, including opposite directions. -/
theorem normalizeState_chord_bound (x y : E) {r : ℝ} (hr : 0 < r)
    (hx : r ≤ ‖x‖) (hy : r ≤ ‖y‖) :
    r * ‖normalizeState x - normalizeState y‖ ≤ ‖x - y‖ := by
  rw [← sq_le_sq₀ (mul_nonneg hr.le (norm_nonneg _)) (norm_nonneg _), mul_pow,
    polar_chord_sq x y (norm_pos_iff.mp (hr.trans_le hx)) (norm_pos_iff.mp (hr.trans_le hy))]
  exact le_add_of_nonneg_of_le (sq_nonneg _) (mul_le_mul_of_nonneg_right
    (by rw [sq]; exact mul_le_mul hx hy hr.le (norm_nonneg _)) (sq_nonneg _))

end TheoremLibrary.Geometry.Sphere
