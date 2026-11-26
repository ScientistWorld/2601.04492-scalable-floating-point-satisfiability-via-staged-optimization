# Method

The paper proposes StageSAT, which turns a QF_FP formula into a sequence of
three optimisation problems of increasing precision.  `method/stagesat.py`
implements it (standard library only) following the paper's Algorithm 1:

For each start-over from a random point of the variable box:

1. **S1 (search only).** Linear equalities `A x = b` are extracted from unit
   equality clauses; the objective is the squared Euclidean distance to the
   affine set, `||x - P(x)||^2`, computed through the Moore-Penrose
   pseudo-inverse of `A A^T`, plus, for every other clause, the product over
   its literals of squared residuals / squared inequality violations.
2. **S2.** The squared-ULP objective: per clause, the product of squared
   floating-point lattice distances of its literals (0 iff the literal holds),
   summed over clauses.  It is zero iff the assignment is a model; a zero is
   validated and returned as SAT.
3. **S3.** An `n`-ULP refinement: minimise the S2 objective over integer
   lattice offsets `n` (|n_j| <= 64) around the S2 incumbent, starting at 0,
   and validate a zero.

Each local minimisation is basin hopping (monotone acceptance) around a
derivative-free local solver: adaptive Nelder-Mead for S1 and S2, and a
bounded discrete pattern search (steps +-1, +-2, ..., +-64 per coordinate) for
S3.  If no start-over reaches a validated zero the answer is `unsat-guess`.

Budgets are counted in start-overs (6), basin-hopping hops (S1 2, S2 1, S3 12)
and objective evaluations (Nelder-Mead `min(3000, 300 + 80 d)`, S3
`min(600, 60 + 12 d)`), never in time, so the output is a deterministic
function of the formula and the seed (7).  `Config` in `method/stagesat.py`
exposes the paper's ablation switches (no S1, no S3, no projection, absolute
residuals, no clause product).

Baselines (`baseline/one_stage.py`): a one-stage squared-residual search that
accepts SAT below a fixed tolerance (Grater-style; it reports spurious models)
and a one-stage squared-ULP search with exact acceptance (XSat-style).
