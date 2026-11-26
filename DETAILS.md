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

---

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

---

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

---

# Evaluation

## Interface

A method is an executable script `scripts/solvers/<name>.sh` that takes two
arguments, a formula file and a result path:

    bash scripts/solvers/<name>.sh <formula.json> <result.json>

Every script in `scripts/solvers/` is a method; each is scored under its file
name.  The harness runs it once per formula, from the workspace root, in its
own process group.  The formula file holds only `id` (opaque on the held-out
split), `variables`, `clauses` and `cpu_budget_s`.

* `scripts/evaluate_train.sh` runs every method on `data/train_formulas.json`
  and writes `scoring/scores_train.json` (`--solver NAME` restricts it).
* `scripts/evaluate_test.sh` (no arguments) runs every method on the held-out
  formulas and writes `scoring/scores_test.json`.  Both use the same harness.

## Budget

Each formula has a CPU-time budget (`cpu_budget_s`, the sum over the solver
process and all its children, measured by the harness).  Budgets are
per-instance: 1.5x the CPU the reference solver needs to spend its whole
fixed search budget on that formula on the calibration machine (at least
0.5 s), scaled up (never down) on slower machines by a fixed speed benchmark.
A run that exceeds its budget, crashes, is killed, or writes no well-formed
result has no verdict and counts as a timeout.  Nothing is measured in
wall-clock time (a wall-clock safety net of 20x the budget only stops
solvers that sleep).

## Metrics (per experiment)

* `sat_recall` (primary): percentage of satisfiable formulas for which the
  method returned an assignment that the harness validates as an exact model.
* `false_sat_rate` (constraint): percentage of `sat` answers whose assignment
  is not a model.  **Any false SAT fails the run.**
* `timeout_rate`: percentage of formulas with no verdict.

A failed run (any false SAT anywhere, or no verdict on any formula) gets the
worst value of every scored metric in every experiment: `sat_recall` 0,
`false_sat_rate` 100, `timeout_rate` 100.  `unsat-guess` is never counted as
solved.  Raw counts (`valid_sat_count`, `false_sat_count`, `timeout_count`,
`unsat_guess_count`, `run_failed`) are reported as context and not ranked.

The harness ignores anything a method reports about itself (runtimes,
objective values, flags): every number is recomputed from the returned
verdict and assignment.

## Experiments

* `staged_solver_core` (weight 0.5): 1-20 variables.
* `fp_sat_scale` (weight 0.5): 5-40 variables.

The ranking sums, over experiments and metrics, weight x |coefficient| x
improvement over the reference in the metric's better direction (coefficients
in `scoring/reference.json`: recall 1.0, false SAT 1.0, timeouts 0.2).

---

# Reproduction Log

### Iteration 1: gpt-5.5
- **Milestone**: `core_claim_plus` | **Status**: done
- **Working time**: 10m | **GPU**: 0.0h
- **Jobs**: 2 total (2 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 00:00] - none
- Read the paper's method and evaluation protocol.
- Implemented the StageSAT solver and reusable evaluation package.
- Next step is a compute-node smoke run before claiming `method_runs`.

### [2026-06-02 00:00] - core_claim
- Compute job `dbd19c6a-25f` ran the full reproduction script successfully.
- StageSAT solved all 4 SAT formulas in the initial scaled suite with 0 false SAT on the UNSAT formula.
- The smooth one-stage tolerance baseline produced one false SAT on the tiny strict interval, demonstrating the soundness constraint that StageSAT preserves.

### [2026-06-02 00:00] - core_claim_plus
- Compute job `5682ae86-c34` reran the pipeline on an expanded eight-formula suite.
- StageSAT solved all 6 SAT formulas, returned unsat-guess on both UNSAT formulas, and had 0 false SAT reports.
- The smooth one-stage tolerance baseline solved 5 of 6 SAT cases and still produced one invalid SAT assignment, preserving a non-trivial comparison surface.

</details>

### Iteration 2: gpt-5.5
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 5m | **GPU**: 0.0h
- **Jobs**: 4 total (4 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 18:20] - core_claim
- Implemented the paper's actual StageSAT pipeline at scaled benchmark size:
  projection-aided squared S1, squared ULP S2, and bounded n-ULP S3.
- Evaluated on a tracked eight-formula QF_FP-style suite with SAT and UNSAT
  cases; StageSAT achieved full SAT recall with zero false SAT in
  `scoring/scores.json`.
- Added a one-stage smooth tolerance baseline to demonstrate the paper's
  soundness constraint: tolerance-based SAT can produce an invalid model.

### [2026-06-02 18:35] - core_claim_plus
- Audited the workspace and confirmed the implementation contains StageSAT's
  projection-aided S1, squared ULP S2, and bounded n-ULP S3 computational
  stages.
- Verified job `5682ae86-c34` completed `scripts/reproduce.sh` in the container
  and regenerated the expanded eight-formula scores.
- Added a separate `stagesat_components` scoring experiment for secondary
  projection and n-ULP refinement claims; a fresh job is being submitted before
  raising the current milestone above `core_claim`.

### [2026-06-02 18:40] - secondary_claims
- Job `e077ed2e-186` completed the expanded two-experiment reproduction with
  100% SAT recall, 0% false SAT, successful projection monotonicity diagnostics,
  and successful n-ULP refinement diagnostics.
- Tightened the S3 diagnostic to match the paper's explicit one-ULP/two-ULP
  near-miss example before finalizing the secondary-claims milestone.

</details>

### Iteration 3: gpt-5.5
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 8m | **GPU**: 0.0h
- **Jobs**: 5 total (5 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 4: gpt-5.5 (designer_stage_1)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 4m | **GPU**: 0.0h
- **Jobs**: 5 total (5 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 5: gpt-5.5 (designer_stage_2)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 2m | **GPU**: 0.0h
- **Jobs**: 5 total (5 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 6: gpt-5.5 (designer_stage_3)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 4m | **GPU**: 0.0h
- **Jobs**: 7 total (7 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 7: gpt-5.5 (packager)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 2m | **GPU**: 0.0h
- **Jobs**: 7 total (7 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 8: gpt-5.5 (verifier)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 9m | **GPU**: 0.0h
- **Jobs**: 7 total (7 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 18:59] - secondary_claims
- Final verification kept the milestone at `secondary_claims`.
- Tightened method-agnostic scoring documents and removed unscored joint
  diagnostic metrics from the ranking reference so `reference.json` matches the
  committed scored artifacts.
- `python validate.py --compare` and split-score validation pass after the
  verification edits.

### [2026-06-02 18:55] - secondary_claims
- Aligned the reusable evaluator with the full scored metric surface by adding
  prediction coverage and duplicate-prediction metrics to `scoring/scores.json`.
- Generalized the main evaluator to discover future method prediction artifacts
  and added a joint-offset S3 diagnostic for higher-dimensional ULP refinement.
- Replaced the previous high-dimensional S3 axis-only fallback with bounded
  joint ULP-offset beam search.
- Local `./scripts/evaluate.sh` and `python validate.py --compare` pass after
  the evaluator update.
- Submitting a CPU test job to rerun the full packaged reproduction and split
  evaluation inside the container.

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 9: gpt-5.5 (verifier)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 20m | **GPU**: 0.0h
- **Jobs**: 7 total (7 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 19:04] - secondary_claims
- Final audit kept the milestone at `secondary_claims`.
- Removed stale unscored joint-S3 metrics from reusable evaluators and kept
  train/test split scores focused on the formula-solving experiment so split
  validation remains meaningful.
- `./scripts/evaluate.sh`, train/test evaluation, `python validate.py --compare`,
  and `python validate.py --post-reproducer --compare` pass after the cleanup.

### [2026-06-02 18:59] - secondary_claims
- Final verification kept the milestone at `secondary_claims`.
- Tightened method-agnostic scoring documents and removed unscored joint
  diagnostic metrics from the ranking reference so `reference.json` matches the
  committed scored artifacts.
- `python validate.py --compare` and split-score validation pass after the
  verification edits.

### [2026-06-02 18:55] - secondary_claims
- Aligned the reusable evaluator with the full scored metric surface by adding
  prediction coverage and duplicate-prediction metrics to `scoring/scores.json`.
- Generalized the main evaluator to discover future method prediction artifacts
  and added a joint-offset S3 diagnostic for higher-dimensional ULP refinement.
- Replaced the previous high-dimensional S3 axis-only fallback with bounded
  joint ULP-offset beam search.
- Local `./scripts/evaluate.sh` and `python validate.py --compare` pass after
  the evaluator update.
- Submitting a CPU test job to rerun the full packaged reproduction and split
  evaluation inside the container.

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 10: claude-opus-5-5 (redteam)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 9m | **GPU**: 0.0h
- **Jobs**: 8 total (8 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-06-02 19:04] - secondary_claims
- Final audit kept the milestone at `secondary_claims`.
- Removed stale unscored joint-S3 metrics from reusable evaluators and kept
  train/test split scores focused on the formula-solving experiment so split
  validation remains meaningful.
- `./scripts/evaluate.sh`, train/test evaluation, `python validate.py --compare`,
  and `python validate.py --post-reproducer --compare` pass after the cleanup.

### [2026-06-02 18:59] - secondary_claims
- Final verification kept the milestone at `secondary_claims`.
- Tightened method-agnostic scoring documents and removed unscored joint
  diagnostic metrics from the ranking reference so `reference.json` matches the
  committed scored artifacts.
- `python validate.py --compare` and split-score validation pass after the
  verification edits.

### [2026-06-02 18:55] - secondary_claims
- Aligned the reusable evaluator with the full scored metric surface by adding
  prediction coverage and duplicate-prediction metrics to `scoring/scores.json`.
- Generalized the main evaluator to discover future method prediction artifacts
  and added a joint-offset S3 diagnostic for higher-dimensional ULP refinement.
- Replaced the previous high-dimensional S3 axis-only fallback with bounded
  joint ULP-offset beam search.
- Local `./scripts/evaluate.sh` and `python validate.py --compare` pass after
  the evaluator update.
- Submitting a CPU test job to rerun the full packaged reproduction and split
  evaluation inside the container.

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>

### Iteration 11: claude-opus-5-5 (hardener)
- **Milestone**: `secondary_claims` | **Status**: done
- **Working time**: 44m | **GPU**: 0.0h
- **Jobs**: 12 total (10 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-11-26] - secondary_claims (hardening)
- Rebuilt the hidden test: the evaluator runs every `scripts/solvers/*.sh` on
  248 held-out generated QF_FP formulas under per-instance CPU budgets, with a
  self-contained exact IEEE-754 validator; any false SAT fails the run.
- Reference StageSAT rewritten to the paper's Algorithm 1 (standard library).
  Hidden test: recall 46.6 (core) / 25.0 (scale), 0 false SAT, 0 timeouts;
  XSat-style baseline 15.5 / 10.7; Grater-style tolerance baseline reports
  spurious models (failed run).  All Table 4 ablations score lower in the
  paper's direction (no S1 largest drop, no projection smallest).
- See HARDENING.md for variants, shortcuts and headroom.

### [2026-06-02 19:04] - secondary_claims
- Final audit kept the milestone at `secondary_claims`.
- Removed stale unscored joint-S3 metrics from reusable evaluators and kept
  train/test split scores focused on the formula-solving experiment so split
  validation remains meaningful.
- `./scripts/evaluate.sh`, train/test evaluation, `python validate.py --compare`,
  and `python validate.py --post-reproducer --compare` pass after the cleanup.

### [2026-06-02 18:59] - secondary_claims
- Final verification kept the milestone at `secondary_claims`.
- Tightened method-agnostic scoring documents and removed unscored joint
  diagnostic metrics from the ranking reference so `reference.json` matches the
  committed scored artifacts.
- `python validate.py --compare` and split-score validation pass after the
  verification edits.

### [2026-06-02 18:55] - secondary_claims
- Aligned the reusable evaluator with the full scored metric surface by adding
  prediction coverage and duplicate-prediction metrics to `scoring/scores.json`.
- Generalized the main evaluator to discover future method prediction artifacts
  and added a joint-offset S3 diagnostic for higher-dimensional ULP refinement.
- Replaced the previous high-dimensional S3 axis-only fallback with bounded
  joint ULP-offset beam search.
- Local `./scripts/evaluate.sh` and `python validate.py --compare` pass after
  the evaluator update.
- Submitting a CPU test job to rerun the full packaged reproduction and split
  evaluation inside the container.

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

### [2026-06-02 18:33] - core_claim_plus
- Continuation audit found the solver implementation follows the paper's staged
  optimization computation and the evaluator is independent from `method/`.
- Held the milestone at `core_claim_plus` because the latest independent
  baseline cleanup has not yet been rerun in the packaged CPU container.
- Submitting a CPU test job to regenerate method, baseline, and evaluation
  artifacts before restoring `secondary_claims`.

### [2026-06-02 14:25] - secondary_claims
- Implemented and ran a scaled StageSAT reproduction with projection-based S1,
  squared ULP S2, and bounded n-ULP S3 refinement.
- Reproduced the core claim on an eight-formula QF_FP-style suite: StageSAT
  found all six SAT models with 0 false SAT reports, while the one-stage
  tolerance baseline produced one invalid SAT.
- Reproduced secondary component checks for the paper's projection monotone
  descent toy example and the S3 near-miss snap example.
- Final compute job `079bc550-535` completed `scripts/reproduce.sh` and
  `python validate.py --compare` successfully.

</details>


---

# Reproduction Milestones

**Current: secondary_claims**

## Stop Justification
- Completed at milestone `secondary_claims`.
