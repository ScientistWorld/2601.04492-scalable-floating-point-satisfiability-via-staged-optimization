# Reproduction Milestones

**Current: secondary_claims**

## Progress Log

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

## Stop Justification
- Completed at milestone `secondary_claims`. Reaching higher milestones would
  require a much larger SMT-LIB benchmark import and additional prior-solver or
  ablation implementations, which is beyond the useful scope of the current
  scaled environment.
