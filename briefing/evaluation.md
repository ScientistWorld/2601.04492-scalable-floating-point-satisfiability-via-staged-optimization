# Evaluation

## Interface

A method is an executable script `scripts/solvers/<name>.sh` that takes two
arguments, a formula file and a result path:

    bash scripts/solvers/<name>.sh <formula.json> <result.json>

Every script in `scripts/solvers/` is a method; each is scored under its file
name.  The harness runs it once per formula, from the workspace root, in its
own process group.  The formula file holds only `id` (opaque on the held-out
split), `variables`, `clauses` and `cpu_budget_s`.

* `scripts/evaluate_train.sh` runs every method on `data/train_formulas.json`
  and writes `scoring/scores_train.json` (`--solver NAME` restricts it).
* `scripts/evaluate_test.sh` (no arguments) runs every method on the held-out
  formulas and writes `scoring/scores_test.json`.  Both use the same harness.

## Budget

Each formula has a CPU-time budget (`cpu_budget_s`, the sum over the solver
process and all its children, measured by the harness).  Budgets are
per-instance: 1.5x the CPU the reference solver needs to spend its whole
fixed search budget on that formula on the calibration machine (at least
0.5 s), scaled up (never down) on slower machines by a fixed speed benchmark.
A run that exceeds its budget, crashes, is killed, or writes no well-formed
result has no verdict and counts as a timeout.  Nothing is measured in
wall-clock time (a wall-clock safety net of 20x the budget only stops
solvers that sleep).

## Metrics (per experiment)

* `sat_recall` (primary): percentage of satisfiable formulas for which the
  method returned an assignment that the harness validates as an exact model.
* `false_sat_rate` (constraint): percentage of `sat` answers whose assignment
  is not a model.  **Any false SAT fails the run.**
* `timeout_rate`: percentage of formulas with no verdict.

A failed run (any false SAT anywhere, or no verdict on any formula) gets the
worst value of every scored metric in every experiment: `sat_recall` 0,
`false_sat_rate` 100, `timeout_rate` 100.  `unsat-guess` is never counted as
solved.  Raw counts (`valid_sat_count`, `false_sat_count`, `timeout_count`,
`unsat_guess_count`, `run_failed`) are reported as context and not ranked.

The harness ignores anything a method reports about itself (runtimes,
objective values, flags): every number is recomputed from the returned
verdict and assignment.

## Experiments

* `staged_solver_core` (weight 0.5): 1-20 variables.
* `fp_sat_scale` (weight 0.5): 5-40 variables.

The ranking sums, over experiments and metrics, weight x |coefficient| x
improvement over the reference in the metric's better direction (coefficients
in `scoring/reference.json`: recall 1.0, false SAT 1.0, timeouts 0.2).
