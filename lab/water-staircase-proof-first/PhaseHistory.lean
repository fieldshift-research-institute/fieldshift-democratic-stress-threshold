import Init

/-! A finite phase-log query for FieldShift–Water Staircase (§9).
    The classifier supplies one phase per observation. This file checks the query over those labels. -/
namespace WaterStaircase

inductive Phase where
  | collapse | recovery | other
  deriving DecidableEq, BEq

inductive History where
  | waiting | collapsed | recovered
  deriving DecidableEq

def step : History → Phase → History
  | .waiting, .collapse => .collapsed
  | .collapsed, .recovery => .recovered
  | state, _ => state

-- Independent specification. A collapse must precede a recovery strictly in list order.
def hasRecovery : List Phase → Bool
  | [] => false
  | .recovery :: _ => true
  | _ :: rest => hasRecovery rest

def collapseThenRecovery : List Phase → Bool
  | [] => false
  | .collapse :: rest => hasRecovery rest || collapseThenRecovery rest
  | _ :: rest => collapseThenRecovery rest

def reached : History → Bool
  | .recovered => true
  | _ => false

def expected : History → List Phase → Bool
  | .waiting, trace => collapseThenRecovery trace
  | .collapsed, trace => hasRecovery trace
  | .recovered, _ => true

private theorem orderedRecoveryImpliesRecovery (trace : List Phase) :
    (hasRecovery trace || collapseThenRecovery trace) = hasRecovery trace := by
  induction trace with
  | nil => rfl
  | cons phase rest ih =>
    cases phase with
    | collapse =>
      simp only [hasRecovery, collapseThenRecovery, Bool.or_self_left]
      exact ih
    | recovery => rfl
    | other => exact ih

theorem fold_matches_spec (trace : List Phase) (initial : History) :
    reached (trace.foldl step initial) = expected initial trace := by
  induction trace generalizing initial with
  | nil => cases initial <;> rfl
  | cons phase rest ih =>
    rw [List.foldl_cons, ih]
    cases initial <;> cases phase <;> try rfl
    exact (orderedRecoveryImpliesRecovery rest).symm

theorem preserves_ordered_recovery (trace : List Phase) :
    reached (trace.foldl step .waiting) = collapseThenRecovery trace :=
  fold_matches_spec trace .waiting

theorem same_summary_preserves_every_continuation
    (left right : List Phase)
    (same : left.foldl step .waiting = right.foldl step .waiting)
    (future : List Phase) :
    collapseThenRecovery (left ++ future) = collapseThenRecovery (right ++ future) := by
  rw [← preserves_ordered_recovery, ← preserves_ordered_recovery,
    List.foldl_append, List.foldl_append, same]

-- Both histories have the same multiset of labels and the same final phase.
theorem last_phase_cannot_decide :
    ([Phase.collapse, .recovery, .other] : List Phase).getLast? =
      ([Phase.recovery, .collapse, .other] : List Phase).getLast? ∧
    collapseThenRecovery [.collapse, .recovery, .other] ≠
      collapseThenRecovery [.recovery, .collapse, .other] := by
  decide

theorem last_phase_and_counts_cannot_decide :
    (∀ label : Phase,
      ([Phase.collapse, .recovery, .other] : List Phase).count label =
        ([Phase.recovery, .collapse, .other] : List Phase).count label) ∧
    ([Phase.collapse, .recovery, .other] : List Phase).getLast? =
      ([Phase.recovery, .collapse, .other] : List Phase).getLast? ∧
    collapseThenRecovery [.collapse, .recovery, .other] ≠
      collapseThenRecovery [.recovery, .collapse, .other] := by
  refine ⟨?_, last_phase_cannot_decide⟩
  intro label
  cases label <;> decide

#print axioms preserves_ordered_recovery
#print axioms same_summary_preserves_every_continuation
#print axioms last_phase_and_counts_cannot_decide

end WaterStaircase
