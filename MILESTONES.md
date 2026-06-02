# Reproduction Milestones

**Current: secondary_claims**

## Progress Log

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
- Completed at milestone `secondary_claims`. Higher milestones would require
  importing the full SMT-COMP/MathSAT/JFS/Grater benchmark campaign and
  additional solver/ablation implementations beyond the compact reusable gym.
