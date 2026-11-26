# Problem

Decide quantifier-free floating-point satisfiability (QF_FP) and produce
models.  Each instance is a CNF formula over IEEE-754 variables; a solver must
return either a concrete assignment that satisfies every clause exactly under
IEEE-754 round-to-nearest-even semantics, or say that it found none.

## Formula format (JSON)

```json
{"id": "p0042",
 "variables": [{"name": "x0", "sort": "float64", "bounds": [-16.0, 16.0]},
               {"name": "x1", "sort": "float32", "bounds": [0.0, 1024.0]}],
 "clauses": [[{"left": "x0", "op": ">", "right": 0.0}],
             [{"left": {"op": "mul", "args": ["x0", "x1"]}, "op": "==", "right": 3.5, "sort": "float32"},
              {"left": "x1", "op": "<=", "right": 2.0}]],
 "cpu_budget_s": 4.2}
```

* `sort` of a variable is `float64` or `float32`; its value must be exactly
  representable in that format and lie inside `bounds` (inclusive).
* A clause is a disjunction of literals `left op right`, `op` one of
  `==, <, <=, >, >=`.  The formula is the conjunction of its clauses.
* Expressions are numbers, variable names, or `{"op": ..., "args": [...]}` with
  `neg`, `abs`, `sqrt`, `add` (n-ary, left to right), `sub`, `mul` (n-ary, left
  to right), `div`.
* Every operation of a literal is evaluated in the literal's `sort`
  (default `float64`) with round-to-nearest-even; constants are rounded to that
  format and a float64 variable read in a float32 literal is rounded to float32.
* A literal is true only if both sides are finite (no NaN, no infinity) and the
  comparison holds; `==` is IEEE equality (`-0.0 == 0.0`).

`data/fpformula.py` is the reference implementation of these semantics
(standard library only); the evaluators carry their own private copy.

## What a solver returns

A JSON object `{"verdict": "sat", "assignment": {"x0": 1.5, "x1": 0.25}}`
(values as JSON numbers or `float.hex` strings), or `{"verdict": "unsat-guess"}`
when no model was found (a non-proof outcome), or `{"verdict": "timeout"}`.

## Instances

The formulas are generated (`data/generator.py`) to mirror the structure of
the paper's SMT-LIB benchmark families: random polynomial constraint systems,
long equality chains anchored at tiny, subnormal, normal and huge magnitudes,
narrow and subnormal feasible windows, products that underflow, catastrophic
cancellation, unrolled numeric programs in SSA form with float32 steps, and
unsatisfiable formulas whose real-valued relaxation is (almost) satisfiable.
Satisfiable formulas are built around a random secret model that is checked
and then discarded.  The visible split is `data/train_formulas.json`
(124 formulas, with labels and family names); the held-out split is a
different draw of the same families that only the evaluator holds.
