# Experiments

Both experiments run every method in `scripts/solvers/` on generated
floating-point formulas, validate every returned model exactly, and give each
formula a fixed CPU budget.  They establish whether a method finds models for
more satisfiable formulas than the reference (benefit) without ever reporting
an assignment that is not a model (constraint) and without exceeding its budget.

## staged_solver_core

Moderate-size formulas (1-20 variables) covering the regimes in which
floating-point satisfiability is delicate: polynomial constraint systems with
exact equalities, equality chains anchored at very small, subnormal, normal and
very large magnitudes, feasible windows only a few representable values wide,
products that underflow, cancellation, short numeric programs with mixed
precision, and unsatisfiable formulas whose real-number relaxation is (nearly)
satisfiable.  It asks whether a method can land exactly on representable
solutions where they exist and refuse to claim one where none exists.

## fp_sat_scale

The same kinds of structure at larger size (5-40 variables): wider polynomial
systems, longer equality chains, longer unrolled programs, and unsatisfiable
cores padded with satisfiable clauses.  It asks whether model finding keeps
working as formulas grow, which is where the reference method falls short.
