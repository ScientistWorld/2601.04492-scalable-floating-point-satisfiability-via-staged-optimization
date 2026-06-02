# Experiment Overview

# Experiments

## staged_solver_core

This experiment checks whether a solver can find valid models on satisfiable
floating-point CNF formulas while avoiding spurious SAT on unsatisfiable cases.
It also records how often the solver falls back to non-proof `unsat-guess` and
whether any formulas time out. The current suite has eight formulas: six SAT
and two UNSAT.

## stagesat_components

This experiment checks whether the reproduced system exhibits the paper's
component-level behavior on focused diagnostic cases. It verifies that the
solver's reported progress aligns with movement toward a simple feasible set
and that a near-miss floating-point assignment can be refined into an exact
valid model. It also includes a higher-dimensional near-miss case where an
exact model requires changing multiple coordinates by ULP offsets together.
