# Overview

**Paper ID:** 2601.04492
**Title:** Scalable Floating-Point Satisfiability via Staged Optimization
**Domain:** Floating-point SMT solving

StageSAT reframes floating-point satisfiability as staged optimisation:
projection-aided smooth descent, a squared-ULP representing function, and a
bounded ULP-lattice refinement.  The paper's claim is that this finds models
for more satisfiable QF_FP formulas than prior optimisation-based solvers
while never reporting a spurious model.

This gym measures exactly that on generated QF_FP-style formulas whose
families mirror the paper's benchmark suites.  Methods are executables run by
the evaluator on every formula under a per-instance CPU budget; SAT answers are
validated bit-exactly, and a single spurious SAT fails the run.  Two
experiments: moderate-size formulas and larger ones (where the paper's method
falls short).  See `briefing/problem.md` and `briefing/evaluation.md`.
