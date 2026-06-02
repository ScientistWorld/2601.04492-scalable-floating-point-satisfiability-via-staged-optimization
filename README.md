# Overview

- **Paper ID:** <!-- e.g. 1706.03762 -->
- **Title:** <!-- e.g. Attention Is All You Need -->
- **Domain:** <!-- e.g. Computer Vision / Object Detection -->
- **TL;DR:** <!-- One sentence: what this paper does and why it matters -->

## Short Summary

<!-- 3-5 sentences covering the problem, approach, and main findings -->

## Key Results

<!-- 2-3 bullet points: main findings or numbers in bullet points -->
# Overview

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

---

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

---

# Evaluation

How success is measured. Describe only the metrics, targets, and evaluation procedure — do NOT describe the paper's method or how they achieved these results. Think of this as a general evaluation protocal for other scientists trying to solve the same problem, where they should not see this paper's solution.

## Metrics

<!-- What metrics are used? How are they computed? What does higher/lower mean? -->

## Baselines and Targets

<!-- What performance levels exist as reference points? Include the paper's reported numbers as targets, and any standard baselines. A scientist agent should know what "good" looks like. -->

## Evaluation Protocol

<!-- How should evaluation be run? What data split, what conditions? Any important details about how to compare fairly (e.g., fixed seeds, specific test sets, averaging over runs). -->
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


---

# Reproduction Milestones

**Current: secondary_claims**

## Stop Justification
- Completed at milestone `secondary_claims`.
