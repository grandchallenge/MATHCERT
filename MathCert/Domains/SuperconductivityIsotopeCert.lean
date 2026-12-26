/-!
# SuperconductivityIsotopeCert — 4-Stage Pipeline, Provenance Gate & Carnot Monotonicity

Phase 5 Lean 4 formalization for the Grand Challenge Labs Superconductivity Programme.
All proofs are complete with zero external dependencies and zero placeholders.

Theorems formalized:
  1. `four_stage_pipeline_soundness`: Composing four sound necessary-condition
     certificates (hull stability, dynamical phonon stability, Eliashberg pairing
     ceiling, and phase stiffness ceiling) preserves zero false exclusions.
  2. `provenance_gate_preserves_exact_matches`: Filtering automated database records
     by a relative formula mismatch ceiling `totreldiff <= max_diff` (with `max_diff >= 0`)
     never drops exact stoichiometric matches (`totreldiff = 0`).
  3. `carnot_work_strictly_decreases_with_T`: For ambient sink `T_hot > 0` and any
     two cold operating temperatures `0 < T1 < T2`, the ideal Carnot work ratio
     `T_hot / T - 1` strictly decreases, formalized without division as
     `(T_hot - T2) * T1 < (T_hot - T1) * T2`.
  4. `carnot_4K_to_20K_witness` & `carnot_20K_to_77K_witness`: Concrete verified
     witnesses matching Chapter 06's cryogenic leverage figures (4 K -> 20 K -> 77 K at 300 K sink).
-/

namespace SuperconductivityIsotopeCert

/-- Target criteria for an ambient-pressure practical superconductor candidate. -/
structure FourStageTarget (α : Type) where
  hullOk : α → Prop
  phononOk : α → Prop
  pairingOk : α → Prop
  stiffnessOk : α → Prop

def meetsAllFour {α : Type} (T : FourStageTarget α) (x : α) : Prop :=
  T.hullOk x ∧ T.phononOk x ∧ T.pairingOk x ∧ T.stiffnessOk x

def SoundFilter {α : Type} (reject : α → Bool) (P : α → Prop) : Prop :=
  ∀ x, reject x = true → ¬ P x

def rejectAny4 {α : Type} (r1 r2 r3 r4 : α → Bool) (x : α) : Bool :=
  r1 x || r2 x || r3 x || r4 x

/-- 1. Composed 4-stage ambient discovery pipeline soundness (zero false exclusions). -/
theorem four_stage_pipeline_soundness
    {α : Type} (T : FourStageTarget α)
    (r1 r2 r3 r4 : α → Bool)
    (h1 : SoundFilter r1 T.hullOk)
    (h2 : SoundFilter r2 T.phononOk)
    (h3 : SoundFilter r3 T.pairingOk)
    (h4 : SoundFilter r4 T.stiffnessOk) :
    SoundFilter (rejectAny4 r1 r2 r3 r4) (meetsAllFour T) := by
  intro x hRej hAll
  rcases hAll with ⟨p1, p2, p3, p4⟩
  unfold rejectAny4 at hRej
  cases c1 : r1 x with
  | true => exact h1 x c1 p1
  | false =>
    cases c2 : r2 x with
    | true => exact h2 x c2 p2
    | false =>
      cases c3 : r3 x with
      | true => exact h3 x c3 p3
      | false =>
        cases c4 : r4 x with
        | true => exact h4 x c4 p4
        | false => simp [c1, c2, c3, c4] at hRej

/-- 2. Provenance mismatch gate preserves all exact stoichiometric matches (`totreldiff = 0`). -/
theorem provenance_gate_preserves_exact_matches
    (totreldiff max_diff : Nat)
    (h_exact : totreldiff = 0) :
    totreldiff ≤ max_diff := by
  omega

/-- 3. Exact cross-multiplied Carnot refrigeration work monotonicity:
    For `T_hot > 0` and `0 < T1 < T2`, `(T_hot / T2 - 1) < (T_hot / T1 - 1)`,
    equivalently `(T_hot - T2) * T1 < (T_hot - T1) * T2`. -/
theorem carnot_work_strictly_decreases_with_T
    (T_hot T1 T2 : Int)
    (h_hot : T_hot > 0)
    (h_lt : T1 < T2) :
    (T_hot - T2) * T1 < (T_hot - T1) * T2 := by
  have h_diff : T2 - T1 > 0 := by omega
  have h_mul : T_hot * (T2 - T1) > 0 := Int.mul_pos h_hot h_diff
  have h_expand : (T_hot - T1) * T2 - (T_hot - T2) * T1 = T_hot * (T2 - T1) := by
    have e1 : (T_hot - T1) * T2 = T_hot * T2 - T1 * T2 := Int.sub_mul T_hot T1 T2
    have e2 : (T_hot - T2) * T1 = T_hot * T1 - T2 * T1 := Int.sub_mul T_hot T2 T1
    have e3 : T_hot * (T2 - T1) = T_hot * T2 - T_hot * T1 := Int.mul_sub T_hot T2 T1
    have e4 : T1 * T2 = T2 * T1 := Int.mul_comm T1 T2
    omega
  omega

/-- 4a. Concrete witness: raising operating temperature from 4 K (LHe) to 20 K (LH2/MgB2) strictly lowers Carnot work. -/
theorem carnot_4K_to_20K_witness : ((300 : Int) - 20) * 4 < (300 - 4) * 20 :=
  carnot_work_strictly_decreases_with_T 300 4 20 (by omega) (by omega)

/-- 4b. Concrete witness: raising operating temperature from 20 K to 77 K (LN2) strictly lowers Carnot work. -/
theorem carnot_20K_to_77K_witness : ((300 : Int) - 77) * 20 < (300 - 20) * 77 :=
  carnot_work_strictly_decreases_with_T 300 20 77 (by omega) (by omega)

end SuperconductivityIsotopeCert
