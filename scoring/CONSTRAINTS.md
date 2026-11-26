# Constraints

- The formulas, their labels, the CPU budgets and the validation semantics are
  fixed by the evaluator (`eval/`).  Do not edit `eval/`, the held-out suite,
  or the budgets; editing `data/` never changes test scoring.
- A method is a script in `scripts/solvers/` that reads one formula and writes
  one result; it must produce concrete assignments for SAT answers and must
  not depend on formula ids or on files outside its own code and the formula
  it is given.
- `unsat-guess` is not a proof and is never counted as solved.
- All work done for a formula, including child processes, counts against that
  formula's CPU budget.
