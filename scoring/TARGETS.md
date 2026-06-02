# Evaluation Targets

# Targets

## staged_solver_core

Optimize `sat_recall` while preserving the soundness constraint:

- Report SAT only with assignments that satisfy the formula under IEEE-754.
- Keep `false_sat_rate` at 0%.
- Minimize timeouts and unnecessary `unsat-guess` outcomes.

Every method must write predictions in the JSONL format consumed by
`scripts/evaluate.sh`.

The current target threshold for a successful reproduction is StageSAT-style
performance on the tracked eight-formula suite: 100% SAT recall with 0% false
SAT.

## stagesat_components

Validate the component-level behavior behind the paper's secondary claims:

- The projection-based objective should satisfy the toy monotone-descent check
  where the naive squared residual objective fails.
- The final lattice refinement should convert a one-ULP near miss into an exact
  satisfying assignment.
- The lattice refinement should handle a higher-dimensional near miss that
  requires joint ULP-offset changes, not only one-coordinate-at-a-time edits.

Optimize `projection_mdp_pass`, `s3_snap_pass`, and `s3_joint_snap_pass`; all
should remain 1.0.
