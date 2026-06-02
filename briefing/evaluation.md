# Evaluation

Evaluation is method-agnostic. A method writes JSONL predictions containing a
formula id, verdict, optional assignment, and runtime. `scripts/evaluate.sh`
loads those predictions and the tracked formula suite, validates reported SAT
assignments independently, and writes `scoring/scores.json`.

Primary benefit metric:

- `sat_recall`: percentage of ground-truth satisfiable formulas for which the
  method reports `sat` with a valid assignment.

Constraint metrics:

- `false_sat_rate` and `false_sat_count`: reported SAT assignments that are not
  valid models. The rate is invalid reported SAT assignments divided by all
  reported SAT assignments.
- `timeout_rate` and `timeout_count`: formulas with no returned outcome.
- `unsat_guess_count`: non-proof UNSAT guesses are tracked separately from SAT
  models and are not counted as proved UNSAT.

Runtime metrics (`mean_runtime_s`, `median_runtime_s`) are reported for context
only. They should not be optimized as the main gym objective because hardware
varies between jobs.
