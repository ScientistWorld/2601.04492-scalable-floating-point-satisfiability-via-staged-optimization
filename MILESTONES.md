# Reproduction Milestones

**Current: core_claim**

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

## Stop Justification
- Not stopped. A fresh container job is being submitted to rerun the expanded
  `scripts/reproduce.sh` end to end.
