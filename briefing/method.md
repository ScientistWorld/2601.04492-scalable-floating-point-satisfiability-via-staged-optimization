# Paper's Method

How the paper approaches the problem, i.e. the paper's core contributions.

## Key Contribution

<!-- What is the paper's main contribution? -->

## Approach

<!-- How does the paper solve the problem? Key ideas, architecture, algorithm. -->

## Main Claims

<!-- What are the paper's central claims? Which are primary vs. secondary? -->
# Method

The paper proposes StageSAT, a three-stage optimization solver for QF_FP
satisfiability.

1. Stage 1 builds a smooth squared-distance objective. Linear equalities are
   extracted into `A x = b`, and the objective uses the squared Euclidean
   distance from the current point to the affine manifold, computed with the
   Moore-Penrose pseudoinverse. Remaining literals use squared residual or
   squared inequality violation terms, with products inside disjunctive
   clauses and sums across clauses.
2. Stage 2 switches to a bit-level squared ULP objective. Each literal distance
   is measured in adjacent IEEE-754 representable values; a clause is zero when
   any literal is satisfied, and the full formula is zero exactly when all
   clauses are satisfied.
3. Stage 3 performs bounded n-ULP lattice refinement around the Stage 2
   incumbent. It steps each coordinate by small integer ULP offsets and
   reevaluates the Stage 2 objective to snap near misses to exact models.

This workspace implements those stages in `method/stagesat.py`. SAT is reported
only when the assignment validates under independent IEEE-754 predicate checks.
