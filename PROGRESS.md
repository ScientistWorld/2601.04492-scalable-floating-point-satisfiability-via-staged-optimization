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

## Remaining

- Higher milestones beyond secondary claims would require importing and running
  a much larger SMT-LIB benchmark campaign and implementing more prior solvers
  or ablations.

## Issues

- The anonymous StageSAT artifact and full benchmark bundle are not present in
  the workspace, so this reproduction uses a compact tracked formula suite.
- The job log paths reported by the scheduler were not visible from this mount,
  but the generated predictions and scores were present and validated.
- Final scheduler logs are visible under `jobs/079bc550-535/` and validation
  passes with `python validate.py --compare`.
- The login-node Python environment lacks NumPy/SciPy, so after the final
  packaging cleanup the reproduction is being rerun as a CPU container test
  rather than by installing packages locally.

## Deviations from Paper

<!-- Do not edit this section unless you deviated from the paper's original setup.
     For each deviation, document: what the paper used, what you substituted, and why.

     ACCEPTABLE deviations (data/resource/scale substitutions — milestones still valid):
       - Replaced a proprietary dataset with a public one
       - Used a smaller model of the same architecture
       - Scaled down training (fewer epochs, smaller batch)
       - Used a different library for the same algorithm

     UNACCEPTABLE deviations (algorithm substitutions — milestones above 'none' are void):
       - Replaced the paper's algorithm with a fundamentally different one
       - Wrote a generic model trained to approximate the method's outputs
         instead of implementing the method's computational steps
-->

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
