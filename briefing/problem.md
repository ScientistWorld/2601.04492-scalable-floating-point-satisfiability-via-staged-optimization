# Problem Definition

What problem does this paper address? Write this so that someone with no knowledge of the paper can understand what needs to be solved and how success is measured.

Do NOT describe the paper's method or solution here — only the problem itself. Think about if a future scientist agent try to solve this problem from scratch without knowing what approach the paper took. If you leak the solution, you compromise the benchmark.

## Research Question

<!-- What problem or challenge does this paper tackle? What gap in existing work does it address? -->

## Why It Matters

<!-- Why is this problem important? What would a good solution enable? Make it short -->

## Success Criteria

<!-- What would a successful solution look like? What properties should it have? This is about the goal, not the paper's specific approach. Make it short -->
# Problem

Solve quantifier-free floating-point satisfiability instances. Each instance is
a CNF formula over IEEE-754 floating-point variables and literals of the form
`left op right`, where `op` is one of `==`, `<`, `<=`, `>`, or `>=`.

A solver must return one of:

- `sat`, with a concrete floating-point assignment that satisfies every clause.
- `unsat-guess`, a non-proof positive-minimum outcome for formulas where the
  solver did not find a model.
- `timeout`, if no decision is produced under the configured budget.

The reusable benchmark suite in this workspace is a small, tracked JSON formula
suite that exercises equality manifolds, strict tiny floating-point intervals,
CNF disjunctions, equality chains, and an unsatisfiable bound contradiction.
It is scaled down from the paper's SMT-LIB benchmark campaign because the
anonymous artifact and benchmark bundle are not present in the workspace.
