import LeanInfoTheory.Shannon.SemanticBridge.Theorems

/-! Finite instance of FieldShift–Water Staircase Proposition 3.2.
    The alphabet of the target may also describe an event derived from a phase log. -/
namespace WaterStaircase

open LeanInfoTheory.Shannon

theorem finite_compression
    {Ω X Y Z : Type} [Fintype X] [Fintype Y] [Fintype Z]
    (p : PMF Ω) (target : Ω → X) (observation : Ω → Y) (compress : Y → Z) :
    mutualInfoOf p target (fun ω => compress (observation ω)) ≤
      mutualInfoOf p target observation :=
  mutualInfoOf_comp_right_le p target observation compress

end WaterStaircase

#print axioms WaterStaircase.finite_compression
