# Reproduction Milestones

**Current: secondary_claims**

## Progress Log

### [2026-11-26] - secondary_claims (hardening)
- Rebuilt the hidden test: the evaluator runs every `scripts/solvers/*.sh` on
  248 held-out generated QF_FP formulas under per-instance CPU budgets, with a
  self-contained exact IEEE-754 validator; any false SAT fails the run.
- Reference StageSAT rewritten to the paper's Algorithm 1 (standard library).
  Hidden test: recall 46.6 (core) / 25.0 (scale), 0 false SAT, 0 timeouts;
  XSat-style baseline 15.5 / 10.7; Grater-style tolerance baseline reports
  spurious models (failed run).  All Table 4 ablations score lower in the
  paper's direction (no S1 largest drop, no projection smallest).
- See HARDENING.md for variants, shortcuts and headroom.

### [2026-06-02 19:04] - secondary_claims
- Final audit kept the milestone at `secondary_claims`.
- Removed stale unscored joint-S3 metrics from reusable evaluators and kept
  train/test split scores focused on the formula-solving experiment so split
  validation remains meaningful.
- `./scripts/evaluate.sh`, train/test evaluation, `python validate.py --compare`,
  and `python validate.py --post-reproducer --compare` pass after the cleanup.

### [2026-06-02 18:59] - secondary_claims
- Final verification kept the milestone at `secondary_claims`.
- Tightened method-agnostic scoring documents and removed unscored joint
  diagnostic metrics from the ranking reference so `reference.json` matches the
  committed scored artifacts.
- `python validate.py --compare` and split-score validation pass after the
  verification edits.

### [2026-06-02 18:55] - secondary_claims
- Aligned the reusable evaluator with the full scored metric surface by adding
  prediction coverage and duplicate-prediction metrics to `scoring/scores.json`.
- Generalized the main evaluator to discover future method prediction artifacts
  and added a joint-offset S3 diagnostic for higher-dimensional ULP refinement.
- Replaced the previous high-dimensional S3 axis-only fallback with bounded
  joint ULP-offset beam search.
- Local `./scripts/evaluate.sh` and `python validate.py --compare` pass after
  the evaluator update.
- Submitting a CPU test job to rerun the full packaged reproduction and split
  evaluation inside the container.

### [2026-06-02 18:35] - secondary_claims
- Post-audit CPU container job `ff7256ef-c0c` completed
  `scripts/reproduce.sh` successfully.
- Regenerated method, baseline, and evaluation artifacts after the independent
  baseline cleanup.
- `python validate.py --compare` passed with StageSAT `sat_recall` 100.0%,
  `false_sat_rate` 0.0%, `projection_mdp_pass` 1.0, and `s3_snap_pass` 1.0.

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
- Completed at milestone `secondary_claims`.
