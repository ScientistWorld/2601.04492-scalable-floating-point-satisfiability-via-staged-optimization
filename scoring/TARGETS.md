# Targets

Both experiments (`staged_solver_core`, `fp_sat_scale`) score the same three
metrics, recomputed by the evaluator from each method's raw answers:

- **Benefit:** raise `sat_recall`, the percentage of satisfiable formulas for
  which the method returns an exactly valid model.
- **Constraint (soundness):** `false_sat_rate` must stay 0.  Any `sat` answer
  whose assignment is not a model fails the whole run: every scored metric of
  every experiment is set to its worst value.
- **Constraint (budget):** keep `timeout_rate` low: every formula has a CPU
  budget; exceeding it, crashing or returning nothing counts as a timeout.

Reference (hidden test): see `scoring/scores_test.json`, row `stagesat`.
Baselines: `ulp_one_stage_baseline` (sound, lower recall) and
`smooth_tolerance_baseline` (reports spurious models, so its run fails).
The paper's own numbers (SMT-LIB suites, 20-minute cap) are kept under
`_paper_*` keys in `scoring/reference.json` for context; they are not on this
gym's scale.
