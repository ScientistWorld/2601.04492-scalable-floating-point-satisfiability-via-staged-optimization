# Reproduction Milestones

**Current: core_claim**

<!-- Milestone levels (update "Current" above as you progress):
  none             — just started, no meaningful progress yet
  method_runs      — the paper's method executes end-to-end without errors
  core_claim       — minimum experiment supports the paper's central claim
  core_claim_plus  — core claim reproduced on additional settings
  secondary_claims — secondary results or contributions reproduced
  majority         — more than half of reported results reproduced
  near_complete    — most results reproduced, only minor gaps remain
  full             — all reported results reproduced
-->

## Progress Log

### [2026-06-02 00:00] - none
- Read the paper's method and evaluation protocol.
- Implemented the StageSAT solver and reusable evaluation package.
- Next step is a compute-node smoke run before claiming `method_runs`.

### [2026-06-02 00:00] - core_claim
- Compute job `dbd19c6a-25f` ran the full reproduction script successfully.
- StageSAT solved all 4 SAT formulas in the initial scaled suite with 0 false SAT on the UNSAT formula.
- The smooth one-stage tolerance baseline produced one false SAT on the tiny strict interval, demonstrating the soundness constraint that StageSAT preserves.

## Stop Justification
- Not stopped; prepared for first compute submission.
