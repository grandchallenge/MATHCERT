/-!
# SuperconductivityParetoCert — Engineering Envelope Pareto Order & Falsification Contract

Phase 3/4 Lean 4 formalization for the Grand Challenge Labs Superconductivity Programme.
All proofs are complete with zero external dependencies and zero placeholders.

Theorems formalized:
  1. `pareto_dominates_irrefl`: Strict Pareto dominance over the multidimensional
     engineering envelope (Tc, stability margin, practicality) is irreflexive.
  2. `pareto_dominates_trans`: Strict Pareto dominance is transitive.
  3. `pareto_dominates_asymm`: Strict Pareto dominance is asymmetric.
  4. `dominated_elimination_preserves_frontier`: Removing any Pareto-dominated
     candidate never eliminates a Pareto-optimal element.
  5. `falsification_contract_soundness`: Under the 4-probe bulk superconductivity
     verification contract (zero resistance, bulk Meissner expulsion, thermodynamic
     specific-heat jump, single-phase XRD identity), failure of ANY single probe
     strictly falsifies a bulk-superconductivity claim.
-/

namespace SuperconductivityParetoCert

/-- Scaled integer engineering profile for a superconducting candidate.
    Higher `tc`, `stab` (e.g. negative hull distance), and `prac` (practicality score) are better. -/
structure EngProfile where
  tc : Int
  stab : Int
  prac : Int

/-- Strict Pareto dominance: `a` is at least as good as `b` on every axis and strictly better on at least one. -/
def dominates (a b : EngProfile) : Prop :=
  (a.tc ≥ b.tc ∧ a.stab ≥ b.stab ∧ a.prac ≥ b.prac) ∧
  (a.tc > b.tc ∨ a.stab > b.stab ∨ a.prac > b.prac)

/-- 1. Irreflexivity of strict Pareto dominance. -/
theorem pareto_dominates_irrefl (a : EngProfile) : ¬ dominates a a := by
  intro h
  rcases h with ⟨_, hgt⟩
  rcases hgt with h1 | h2 | h3 <;> omega

/-- 2. Transitivity of strict Pareto dominance. -/
theorem pareto_dominates_trans (a b c : EngProfile)
    (hab : dominates a b) (hbc : dominates b c) : dominates a c := by
  rcases hab with ⟨⟨h1, h2, h3⟩, hgt1⟩
  rcases hbc with ⟨⟨k1, k2, k3⟩, _⟩
  refine ⟨⟨by omega, by omega, by omega⟩, ?_⟩
  rcases hgt1 with g1 | g2 | g3
  · left; omega
  · right; left; omega
  · right; right; omega

/-- 3. Asymmetry of strict Pareto dominance. -/
theorem pareto_dominates_asymm (a b : EngProfile)
    (hab : dominates a b) : ¬ dominates b a := by
  intro hba
  exact pareto_dominates_irrefl a (pareto_dominates_trans a b a hab hba)

/-- A candidate `x` is Pareto-optimal in a finite set `S` if no element of `S` strictly dominates it. -/
def isParetoOptimal (S : List EngProfile) (x : EngProfile) : Prop :=
  x ∈ S ∧ ∀ y ∈ S, ¬ dominates y x

/-- 4. Eliminating a dominated candidate never removes a Pareto-optimal element. -/
theorem dominated_elimination_preserves_frontier
    (S : List EngProfile) (x y : EngProfile)
    (hyS : y ∈ S)
    (hdom : dominates y x) :
    ¬ isParetoOptimal S x := by
  intro hopt
  exact hopt.2 y hyS hdom

/-- 4-probe experimental verification outcome for a candidate bulk superconductor. -/
structure VerificationProbes where
  zeroResistance : Bool
  bulkMeissner : Bool
  specificHeatJump : Bool
  singlePhaseXRD : Bool

/-- A claim passes the GCL bulk superconductivity verification contract iff all four probes pass. -/
def verifiedBulkSC (p : VerificationProbes) : Prop :=
  p.zeroResistance = true ∧
  p.bulkMeissner = true ∧
  p.specificHeatJump = true ∧
  p.singlePhaseXRD = true

/-- 5. Falsification contract soundness:
    If ANY one of the four independent probes fails (e.g., resistance drops without
    bulk Meissner expulsion, or XRD exposes a Cu2S impurity phase), the bulk
    superconductivity claim is strictly falsified. -/
theorem falsification_contract_soundness (p : VerificationProbes)
    (h_fail : p.zeroResistance = false ∨ p.bulkMeissner = false ∨
              p.specificHeatJump = false ∨ p.singlePhaseXRD = false) :
    ¬ verifiedBulkSC p := by
  intro h
  rcases h with ⟨hR, hM, hC, hX⟩
  rcases h_fail with f | f | f | f
  · rw [hR] at f; cases f
  · rw [hM] at f; cases f
  · rw [hC] at f; cases f
  · rw [hX] at f; cases f

end SuperconductivityParetoCert
