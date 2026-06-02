# Targets

## staged_solver_core

Optimize `sat_recall` while preserving the soundness constraint:

- Report SAT only with assignments that satisfy the formula under IEEE-754.
- Keep `false_sat_rate` at 0%.
- Minimize timeouts. `unsat-guess` outcomes are recorded as diagnostic context
  because they are non-proof verdicts rather than scored SAT claims.

Every method must write predictions in the JSONL format consumed by
`scripts/evaluate.sh`.

The current target threshold for a successful reproduction is complete SAT
recall on the tracked eight-formula suite with 0% false SAT.

## stagesat_components

Validate focused secondary behaviors that support reliable floating-point
search:

- Progress diagnostics should move a candidate closer to a simple feasible set.
- A near-miss floating-point assignment should be corrected into an exact valid
  satisfying assignment.
- Diagnostic reductions should be positive rather than merely reporting pass
  flags.

Optimize all nonzero-coefficient pass metrics in this experiment; each should
remain 1.0.
