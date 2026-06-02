# Evaluation

How success is measured. Describe only the metrics, targets, and evaluation procedure — do NOT describe the paper's method or how they achieved these results. Think of this as a general evaluation protocal for other scientists trying to solve the same problem, where they should not see this paper's solution.

## Metrics

<!-- What metrics are used? How are they computed? What does higher/lower mean? -->

## Baselines and Targets

<!-- What performance levels exist as reference points? Include the paper's reported numbers as targets, and any standard baselines. A scientist agent should know what "good" looks like. -->

## Evaluation Protocol

<!-- How should evaluation be run? What data split, what conditions? Any important details about how to compare fairly (e.g., fixed seeds, specific test sets, averaging over runs). -->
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
