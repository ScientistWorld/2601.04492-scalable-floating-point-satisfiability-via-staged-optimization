# Reproduction Milestones

**Current: core_claim_plus**

## Progress Log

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

## Stop Justification
- Pending post-audit CPU container rerun. If it passes, the reproduction can
  restore `secondary_claims`; higher milestones would require importing the full
  SMT-COMP/MathSAT/JFS/Grater benchmark campaign and additional solver/ablation
  implementations beyond the compact reusable gym.
