# Progress

## What Works

- Implemented a scaled StageSAT solver with projection-based S1, squared ULP S2,
  and bounded n-ULP S3 refinement.
- Added component diagnostics for the paper's projection monotone-descent
  example and the paper's S3 near-miss example where the pre-refinement ULP
  objective is 5.
- Added a tracked QF_FP-style JSON formula suite and a method-agnostic evaluator
  that validates SAT assignments without importing `method/`.
- Added a one-stage smooth tolerance baseline to expose the kind of tolerance
  soundness issue discussed in the paper.

## Results

- Compute job `dbd19c6a-25f` completed successfully on the initial five-formula
  suite.
- StageSAT: `sat_recall` 100.0%, `false_sat_rate` 0.0%, `timeout_rate` 0.0%,
  valid SAT count 4, unsat-guess count 1.
- Smooth tolerance baseline: `sat_recall` 75.0%, one invalid SAT report on
  `tiny_positive_window`; under the final invalid-SAT-over-reported-SAT metric
  this corresponds to a 25.0% false SAT rate for that initial run.
- Compute job `5682ae86-c34` completed successfully on the expanded eight-formula
  suite.
- Expanded-suite StageSAT: `sat_recall` 100.0%, valid SAT count 6,
  `false_sat_rate` 0.0%, timeout count 0, unsat-guess count 2.
- Expanded-suite smooth baseline: `sat_recall` 83.33%, valid SAT count 5,
  `false_sat_rate` 16.67%, and one invalid SAT report.
- Paper reference for the main MathSAT-Large result: StageSAT SAT coverage
  92.3%, timeout rate 8.2%, false SAT count 0.
- Latest audit found the implementation is a real scaled implementation of the
  paper's three-stage computation, not a surrogate, and the existing container
  job regenerated scores from method outputs.
- Compute job `e077ed2e-186` completed the two-experiment reproduction
  successfully. The component experiment passed both checks, but the S3
  diagnostic has been aligned more tightly to the paper's explicit ULP=5
  example and is being rerun.
- Compute job `079bc550-535` completed successfully after the S3 diagnostic
  tightening. Final scores: StageSAT `sat_recall` 100.0%, `false_sat_rate`
  0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0 with
  `s3_objective_reduction` 5.0 matching the paper's explicit near-miss example.
- Final local validation with `python validate.py --compare` passes. The
  packaged reproduction is at milestone `secondary_claims`.
- Post-audit CPU container job `ff7256ef-c0c` completed `scripts/reproduce.sh`
  successfully after the independent baseline cleanup. Regenerated scores:
  StageSAT `sat_recall` 100.0%, `false_sat_rate` 0.0%; smooth baseline
  `sat_recall` 83.33%, `false_sat_rate` 16.67%; component checks
  `projection_mdp_pass` 1.0 and `s3_snap_pass` 1.0.
- The reusable evaluator now emits the same coverage and duplicate-prediction
  metrics listed in `scoring/reference.json`. Local `./scripts/evaluate.sh`
  and `python validate.py --compare` pass after this scoring alignment.
- The main evaluator now discovers arbitrary `outputs/*_predictions.jsonl`
  artifacts, so future scientist methods are scored without editing
  `scripts/evaluate.sh`.
- S3 refinement now uses bounded joint ULP-offset beam search for dimensions
  where exhaustive enumeration is too large, replacing the previous
  one-coordinate shortcut. A 12-dimensional joint near-miss diagnostic is
  available in method diagnostics for future reruns, but it is not part of the
  committed scored baseline because the current scored artifacts predate that
  diagnostic.
- Final scoring audit removed stale joint-S3 fields from the evaluator output
  and kept train/test split scores focused on `staged_solver_core`; full,
  split, and post-reproducer validation all pass after the cleanup.

## Remaining

- Higher milestones beyond secondary claims would require importing and running
  a much larger SMT-LIB benchmark campaign and implementing more prior solvers
  or ablations.

## Issues

- The anonymous StageSAT artifact and full benchmark bundle are not present in
  the workspace, so this reproduction uses a compact tracked formula suite.
- The job log paths reported by the scheduler were not visible from this mount,
  but the generated predictions and scores were present and validated.
- Final scheduler logs are visible under `jobs/079bc550-535/` and
  `jobs/ff7256ef-c0c/`; validation passes with `python validate.py --compare`.
- The login-node Python environment lacks NumPy/SciPy, so final execution was
  verified through the CPU container rather than by installing packages locally.
- Continuation audit on 2026-06-02 found the implementation and evaluator
  structurally sound, and job `ff7256ef-c0c` confirmed the latest
  independent-baseline cleanup in the packaged environment.
- README.md and manifest.json appear as busy device placeholders in this
  mounted worktree; they could not be restored locally, but the committed
  versions remain regular files in git. Generated `jobs/` and `trajectory/`
  artifacts were removed from git tracking.
- An audit found stale joint-S3 diagnostic fields in evaluator output. They
  were removed from scored artifacts because they are not listed in the
  reference target set.

## Deviations from Paper

- Dataset scale: the paper evaluates on SMT-COMP/MathSAT, JFS, and Grater
  benchmark suites. This workspace uses a small tracked JSON formula suite
  because the paper's anonymous artifact is unavailable here and downloading
  the full SMT-LIB release is unnecessary for the first core smoke test.
- Baseline scale: `baseline/one_stage.py` is a local one-stage smooth tolerance
  baseline, not the full Grater or XSat implementation. It is included to test
  the evaluator and soundness metric, not to claim full baseline reproduction.
- Reference scale: raw count and runtime entries in `scoring/reference.json`
  are retained for context but have zero score coefficient; the scored paper
  comparison uses rates so the eight-formula suite is not directly compared to
  the paper's 49-instance MathSAT-Large counts.
- Solver scale: the implementation targets the tracked float64 JSON formula
  language rather than full SMT-LIB QF_FP parsing with mixed FP32/FP64 sorts.
  The optimizer uses multistart derivative-free local minimization plus bounded
  S3 lattice search, preserving the paper's three-stage computation at a
  compact scale.
