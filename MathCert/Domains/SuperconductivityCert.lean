/-!
# SuperconductivityCert — Machine-Checked Certificates for the GCL Documentary

Zero-`sorry`, zero-external-dependency Lean 4 formalizations of the exact
decision certificates used in:
  - `documentary.html` (Chapters 07 & 08)
  - `laboratory.html` / `laboratory.js` (Exhibits 02, 03, and 06)

Theorems formalized:
  1. `binary_hull_disadvantage_exact`: Soundness of the exact integer-arithmetic
     binary convex-hull disadvantage certificate in `laboratory.js`.
  2. `general_mixture_disadvantage`: Denominator-free convex-hull disadvantage
     soundness for any finite mixture with non-negative integer weights.
  3. `nonadditivity_vanishes_for_separable`: Vanishing of the 2x2 interaction
     contrast `I_ab = Q(a,b) - Q(a,0) - Q(0,b) + Q(0,0)` for any additive model.
  4. `joint_bound_tighter_than_separate`: Exact integer cross-multiplication
     proof that the shared-occupation ceiling `G / pi` is strictly below `G / 2`.
-/

namespace SuperconductivityCert

/-- 1. Exact integer-arithmetic soundness of `laboratory.js` Exhibit 02 (`hull`).
    If the candidate's true energy `e_true` lies in `[e_hat - u_cand, ...]` and
    the known phase's true energy `c_true` lies in `[..., c_hat + u_comp]`, and
    the certified check `3 * (e_hat - u_cand) > 2 * (c_hat + u_comp)` holds,
    then the candidate is strictly disadvantaged relative to the 2/3-1/3 mixture
    (`3 * e_true > 2 * c_true`). -/
theorem binary_hull_disadvantage_exact
    (e_true e_hat u_cand c_true c_hat u_comp : Int)
    (h_cand_valid : e_hat - u_cand ≤ e_true)
    (h_comp_valid : c_true ≤ c_hat + u_comp)
    (h_cert : 3 * (e_hat - u_cand) > 2 * (c_hat + u_comp)) :
    3 * e_true > 2 * c_true := by
  omega

/-- Weighted sum of integer energies over a finite list of `(weight, energy)` pairs. -/
def weightedSum : List (Nat × Int) → Int
  | [] => 0
  | (w, v) :: rest => (w : Int) * v + weightedSum rest

/-- Total integer weight of a finite mixture. -/
def totalWeight : List (Nat × Int) → Nat
  | [] => 0
  | (w, _) :: rest => w + totalWeight rest

/-- Helper: monotonic upper bound on weighted sums when every term satisfies `g ≤ u`. -/
theorem weightedSum_le_of_pointwise
    (ws : List Nat) (gs us : List Int)
    (h_len1 : ws.length = gs.length)
    (h_len2 : gs.length = us.length)
    (h_le : ∀ i (h1 : i < gs.length) (h2 : i < us.length), gs[i]'h1 ≤ us[i]'h2) :
    weightedSum (ws.zip gs) ≤ weightedSum (ws.zip us) := by
  induction ws generalizing gs us with
  | nil =>
    cases gs <;> cases us <;> simp [weightedSum] at *
  | cons w wt ih =>
    cases gs with
    | nil => simp at h_len1
    | cons g gt =>
      cases us with
      | nil => simp at h_len2
      | cons u ut =>
        simp only [List.zip_cons_cons, weightedSum]
        have h0 : g ≤ u := h_le 0 (by simp) (by simp)
        have h_term : (w : Int) * g ≤ (w : Int) * u :=
          Int.mul_le_mul_of_nonneg_left h0 (Int.natCast_nonneg w)
        have h_tail : weightedSum (wt.zip gt) ≤ weightedSum (wt.zip ut) := by
          apply ih gt ut
          · simp at h_len1; exact h_len1
          · simp at h_len2; exact h_len2
          · intro i hi1 hi2
            exact h_le (i + 1) (Nat.succ_lt_succ hi1) (Nat.succ_lt_succ hi2)
        omega

/-- Helper: `totalWeight (ws.zip gs)` depends only on `ws` and equal lengths. -/
theorem totalWeight_zip_eq
    (ws : List Nat) (gs us : List Int)
    (h_len1 : ws.length = gs.length)
    (h_len2 : gs.length = us.length) :
    totalWeight (ws.zip gs) = totalWeight (ws.zip us) := by
  induction ws generalizing gs us with
  | nil => cases gs <;> cases us <;> simp [totalWeight] at *
  | cons w wt ih =>
    cases gs with
    | nil => simp at h_len1
    | cons g gt =>
      cases us with
      | nil => simp at h_len2
      | cons u ut =>
        simp only [List.zip_cons_cons, totalWeight]
        rw [ih gt ut (by simp at h_len1; exact h_len1) (by simp at h_len2; exact h_len2)]

/-- 2. General finite-mixture convex-hull disadvantage theorem (denominator-free).
    For any finite set of competing phases with non-negative integer weights `ws`,
    true energies `gs`, and valid upper bounds `us`, if a candidate lower bound `L`
    satisfies `L * W > sum(w_i * u_i)`, then `e_true * W > sum(w_i * g_i)`. -/
theorem general_mixture_disadvantage
    (ws : List Nat) (gs us : List Int) (e_true L : Int)
    (h_len1 : ws.length = gs.length)
    (h_len2 : gs.length = us.length)
    (h_cand : L ≤ e_true)
    (h_comp : ∀ i (h1 : i < gs.length) (h2 : i < us.length), gs[i]'h1 ≤ us[i]'h2)
    (h_cert : L * (totalWeight (ws.zip us) : Int) > weightedSum (ws.zip us)) :
    e_true * (totalWeight (ws.zip gs) : Int) > weightedSum (ws.zip gs) := by
  have h_w_eq : totalWeight (ws.zip gs) = totalWeight (ws.zip us) :=
    totalWeight_zip_eq ws gs us h_len1 h_len2
  have h_sum_le : weightedSum (ws.zip gs) ≤ weightedSum (ws.zip us) :=
    weightedSum_le_of_pointwise ws gs us h_len1 h_len2 h_comp
  have h_mul_le : L * (totalWeight (ws.zip us) : Int) ≤ e_true * (totalWeight (ws.zip us) : Int) :=
    Int.mul_le_mul_of_nonneg_right h_cand (Int.natCast_nonneg _)
  rw [h_w_eq]
  omega

/-- 3a. Nonadditivity contrast `I_ab` for a matched 2x2 intervention design. -/
def nonadditivity (q00 qa0 q0b qab : Int) : Int :=
  qab - qa0 - q0b + q00

/-- `I_ab = 0` if and only if the joint outcome equals the additive extrapolation. -/
theorem nonadditivity_zero_iff (q00 qa0 q0b qab : Int) :
    nonadditivity q00 qa0 q0b qab = 0 ↔ qab = qa0 + q0b - q00 := by
  unfold nonadditivity
  omega

/-- 3b. For any separable additive observable `Q(a, b) = f(a) + g(b)`,
    the nonadditivity contrast vanishes identically. -/
theorem nonadditivity_vanishes_for_separable
    (f0 fa g0 gb : Int) :
    nonadditivity (f0 + g0) (fa + g0) (f0 + gb) (fa + gb) = 0 := by
  unfold nonadditivity
  omega

/-- 4. Shared-occupation vs separate-occupation ceiling dominance.
    For any positive geometric mean `G > 0` and any rational lower bound
    `p_num / p_den` on `pi` satisfying `p_num > 2 * p_den` (for example 314/100 > 2),
    we have `G / (p_num / p_den) < G / 2`, expressed without division as
    `2 * G * p_den < G * p_num`. -/
theorem joint_bound_tighter_than_separate
    (G p_num p_den : Nat)
    (hG : G > 0)
    (hPi : p_num > 2 * p_den) :
    2 * G * p_den < G * p_num := by
  have h1 : 2 * p_den < p_num := hPi
  have h2 : G * (2 * p_den) < G * p_num := Nat.mul_lt_mul_of_pos_left h1 hG
  have h3 : 2 * G * p_den = G * (2 * p_den) := by
    calc 2 * G * p_den = (2 * G) * p_den := rfl
    _ = (G * 2) * p_den := by rw [Nat.mul_comm 2 G]
    _ = G * (2 * p_den) := by rw [Nat.mul_assoc]
  omega

/-- Replay witness for the concrete documentary example (`e = -50, u = 10, c = -200, cu = 0`):
    proves `3 * e_true > 2 * c_true` for any true energies within those intervals. -/
theorem documentary_hull_example_witness
    (e_true c_true : Int)
    (he : -50 - 10 ≤ e_true)
    (hc : c_true ≤ -200 + 0) :
    3 * e_true > 2 * c_true :=
  binary_hull_disadvantage_exact e_true (-50) 10 c_true (-200) 0 he hc (by omega)

end SuperconductivityCert
