# Progress

## What Works

- Implemented a scaled StageSAT solver with projection-based S1, squared ULP S2,
  and bounded n-ULP S3 refinement.
- Added a tracked QF_FP-style JSON formula suite and a method-agnostic evaluator
  that validates SAT assignments without importing `method/`.
- Added a one-stage smooth tolerance baseline to expose the kind of tolerance
  soundness issue discussed in the paper.

## Results

- Pending compute-node smoke run. Paper reference for the main MathSAT-Large
  result: StageSAT SAT coverage 92.3%, timeout rate 8.2%, false SAT count 0.

## Remaining

- Run `scripts/reproduce.sh` on a compute node.
- Inspect `scoring/scores.json`; if StageSAT fails to beat the smooth baseline
  or reports false SAT, fix the implementation and resubmit.

## Issues

- The anonymous StageSAT artifact and full benchmark bundle are not present in
  the workspace, so this reproduction uses a compact tracked formula suite.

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

- Dataset scale: the paper evaluates on SMT-COMP/MathSAT, JFS, and Grater
  benchmark suites. This workspace uses a small tracked JSON formula suite
  because the paper's anonymous artifact is unavailable here and downloading
  the full SMT-LIB release is unnecessary for the first core smoke test.
- Baseline scale: `baseline/one_stage.py` is a local one-stage smooth tolerance
  baseline, not the full Grater or XSat implementation. It is included to test
  the evaluator and soundness metric, not to claim full baseline reproduction.
