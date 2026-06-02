# Scientist Constraints

# Constraints

The benchmark formulas in `data/benchmark_formulas.json` are fixed for scoring.
Do not change labels, bounds, formula clauses, or evaluator validation logic to
improve scores.

Future methods may change solver internals, optimizers, starting-point policy,
or refinement strategy, but must output the same prediction schema and must not
hardcode formula ids to verdicts.

`unsat-guess` is not a proof of unsatisfiability. It is tracked separately and
must not be counted as a successful SAT model.
