# Overview

**Paper ID:** 2601.04492
**Title:** Scalable Floating-Point Satisfiability via Staged Optimization
**Domain:** Floating-point SMT solving

StageSAT reframes floating-point satisfiability as staged optimization: smooth
projection-aided descent, squared ULP optimization, and bounded ULP lattice
refinement. The central claim is that this finds many satisfiable QF_FP models
while avoiding spurious SAT reports.

The packaged reproduction uses a compact JSON formula suite to exercise the
paper's core mechanisms and scores both benefit (`sat_recall`) and soundness
constraints (`false_sat_rate`). Two compute jobs reproduced the core pattern:
StageSAT found all SAT models in the expanded suite with zero false SAT, while
the one-stage tolerance baseline accepted an invalid near-zero assignment.

---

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

---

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

---

# Evaluation

Evaluation is method-agnostic. A method writes JSONL predictions containing a
formula id, verdict, optional assignment, and runtime. `scripts/evaluate.sh`
loads those predictions and the tracked formula suite, validates reported SAT
assignments independently, and writes `scoring/scores.json`.

Primary benefit metric:

- `sat_recall`: percentage of ground-truth satisfiable formulas for which the
  method reports `sat` with a valid assignment.

Constraint metrics:

- `false_sat_rate` and `false_sat_count`: reported SAT assignments that are not
  valid models. The rate is invalid reported SAT assignments divided by all
  reported SAT assignments.
- `timeout_rate` and `timeout_count`: formulas with no returned outcome.
- `unsat_guess_count`: non-proof UNSAT guesses are tracked separately from SAT
  models and are not counted as proved UNSAT.

Runtime metrics (`mean_runtime_s`, `median_runtime_s`) are reported for context
only. They should not be optimized as the main gym objective because hardware
varies between jobs.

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


---

# Reproduction Milestones

**Current: secondary_claims**

## Stop Justification
- Completed at milestone `secondary_claims`.
