# Experiments

## staged_solver_core

This experiment checks whether a solver can find valid models on satisfiable
floating-point CNF formulas while avoiding spurious SAT on unsatisfiable cases.
It also records how often the solver falls back to non-proof `unsat-guess` and
whether any formulas time out. The current suite has eight formulas: six SAT
and two UNSAT.

## stagesat_components

This experiment checks secondary behaviors on focused diagnostic cases. It
verifies that reported progress aligns with movement toward a simple feasible
set and that a near-miss floating-point assignment can be corrected into an
exact valid model.
