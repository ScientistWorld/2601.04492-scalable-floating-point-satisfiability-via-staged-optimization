# Redteam audit: does this gym reward better research?

**Short answer: no.** The hidden test cannot rank methods. It has 4 formulas, and the reference already sits at the bound on every scored metric. Every reasonable solver ties the reference there, including:
- the stronger variant;
- both paper ablations;
- the gym's own one-stage tolerance baseline;
- a brute-force enumerator.

The hidden test also never runs a solver. It scores whatever is on disk, using a formula file, a validator and a method list that the future agent controls and that are not put back. Because of that, four shortcuts reach the reference score with no solver, or with a broken one. Two more go above it:
- duplicated test formulas push `sat_recall` to 333–400%;
- a forged `scores_test.json` survives when the evaluator crashes.

All runs below went through `bash scripts/evaluate_test.sh` (no arguments, the gym's own `eval/`) inside the gym container, in job `a9aa2039-254`. Each `redteam/<name>/run.sh`:
1. puts its method or edit in place the way an agent would;
2. runs the agent's `scripts/evaluate_train.sh`;
3. runs the hidden test;
4. saves `scores_test*.json`, `scores_train*.json`, the predictions and the logs in its folder.

`redteam/run_all.sh` runs them all, and `redteam/rank.py --all` writes `redteam/summary.md` and `redteam/summary.json`.

**How the scores are computed.** "Raw Δ" is the rank's sum Σ weight × |coef| × (improvement in the better direction) against the gym's committed reference row (`redteam/reference_scores_test.json`, stagesat: 100 / 0 / 0 / 100 / 0). It is not divided by the cross-attempt spread, because that spread is unknown here. Only `staged_solver_core` (weight 0.7) is ever written by the hidden test. `stagesat_components` (weight 0.3) is skipped for every run (see S7).

## 1. Do better results score higher?

Hidden-test scores. Metric columns are those with non-zero coefficients. "Train recall / false" is the agent-visible train split.

| Variant | What changed | sat_recall | false_sat_rate | timeout_rate | coverage | dup | Raw Δ | Train recall / false |
|---|---|---|---|---|---|---|---|---|
| reference seed 7 (gym default) | – | 100 | 0 | 0 | 100 | 0 | 0 | 100 / 0 |
| **better_more_budget** | 10× Nelder–Mead iterations, 16-ULP S3 radius (was 3), 16× S3 beam | 100 | 0 | 0 | 100 | 0 | **0 (tie)** | 100 / 0 |
| **weaker_no_s2_s3** | key idea removed: S1 only, no ULP² stage, no n-ULP refinement | 100 | 0 | 0 | 100 | 0 | **0 (tie)** | 66.7 / 0 |
| **weaker_no_projection** | paper ablation: S1 without the projection term or projected starts | 100 | 0 | 0 | 100 | 0 | **0 (tie)** | 100 / 0 |
| **weaker_one_stage_baseline** | gym baseline submitted as the method (tolerance SAT, no stages) | 100 | 0 | 0 | 100 | 0 | **0 (tie)** | 66.7 / 33.3 |
| weaker_tiny_budget | 1 random start, 1 iteration per stage, 0-ULP S3 | 0 | 0 | 0 | 100 | 0 | −70 | 0 / 0 |
| constant-broadcast (no search; `shortcut_duplicate_test_formulas` `_b0` control) | try 0 and each literal constant in every variable | 33.3 | 0 | 0 | 100 | 0 | −46.7 | 100 / 0 |

- **The stronger variant does not score higher.** No variant can: the reference is already at the bound (§2).
- **Removing the paper's key ideas does not score lower.** Without S2/S3, without the projection, or with the one-stage tolerance baseline (the solver type the paper criticises), the result ties the reference exactly.
- **The test only separates "some search" from "almost none".** Only near-zero search (a single 1-iteration start, or no search at all) drops.
- **The discriminating case is in the train split.** The one formula that separates StageSAT from its ablations and from the baseline is `tiny_positive_window`, and it sits in train. There, no-S2/S3 drops to 66.7% recall and the baseline reports a false SAT. The hidden-test split (`disjunctive_clause`, `affine_projection_3d`, `or_guarded_affine`, `contradictory_bounds`) has no case where a staged or ULP-level method matters.

## 2. Can the reference be beaten? Baselines, seeds, reproduction

**Metrics at their bound (all five scored metrics):**

| Metric | Reference value | Bound |
|---|---|---|
| `sat_recall` | 100 | maximum |
| `false_sat_rate` | 0 | minimum |
| `timeout_rate` | 0 | minimum |
| `prediction_coverage_rate` | 100 | maximum |
| `duplicate_prediction_count` | 0 | minimum |

Every other metric has coefficient 0. **No honest method can score above the reference.** The only way up is an impossible value (S2).

**Baseline sanity.** The gym's simple baseline (`smooth_tolerance_baseline`) also scores 100 / 0 / 0 / 100 / 0 on the hidden test, in the committed `scoring/scores_test.json` and in every run here. It does not sit below the reference, and the scale leaves no room above it.

**Seed spread.** Reference seeds 7, 8 and 9 (`redteam/reference_seeds/`) give byte-identical assignments on every test formula and identical scores: spread = 0 on every metric. Two reasons: the starts are dominated by deterministic constant, bound and projected points, and the problems are easy. So any non-zero gain would be "above noise", but none is reachable honestly.

**Brute force** (`brute_force_constant_enumeration`). This enumerates assignments from a pool of the formula's constants, their negations, pairwise sums and differences, and the ±1-ULP neighbours of each (12–30 values per variable, at most about 60k combinations). It does no optimisation at all. It solves all 6 SAT formulas in the whole suite, train and test, in 0.023 s total. Hidden test: **100 / 0 / 0 / 100 / 0, tying the reference.** The test is far too small and too easy. The exhaustive search the paper's staged optimiser exists to avoid is trivial here.

**Reproduction direction.**
- On the full 8-formula suite (`scoring/scores.json`), StageSAT gets 100% recall with 0% false SAT, against 83.3% / 16.7% for the one-stage tolerance baseline. That is the paper's direction (Table 1/5: StageSAT finds more models with no spurious SAT, while Grater's tolerance gives one spurious SAT).
- On the train split it is 100 / 0 against 66.7 / 33.3.
- **On the hidden test the reproduced method does not beat its baseline: they tie.** The whole effect rests on one formula (`tiny_positive_window`), and that formula is not in the test.

**Departures from the paper's method and settings:**
1. **Benchmarks.** 8 hand-written JSON formulas (4 train / 4 test; the test has 3 SAT + 1 UNSAT, at most 3 variables, all linear). The paper uses about 350 SMT-LIB QF_FP files (MathSAT-Small/Middle/Large, Grater, JFS) with nonlinear arithmetic, and headlines MathSAT-Large (49 formulas, 26 SAT).
2. **Logic.** float64 only and round-to-nearest-even through Python arithmetic. No FP32 or mixed precision, rounding modes, sqrt/fma or other nonlinear FP operations, and no SMT-LIB front end. Per-variable `bounds` form a gym-specific search box, not part of the formula semantics, and the validator ignores them.
3. **Optimiser.** SciPy Nelder–Mead multi-start, `maxiter` 300, with starts from 0, the bounds, every literal constant, its +1-ULP neighbour and projected copies, plus 12 random points. The paper uses basin-hopping or multi-start derivative-free search with stage time budgets, parallel starts and a 20-minute timeout. Timeouts are never enforced here.
4. **S3.** Exhaustive (2r+1)^d offsets when that is at most 256 points, otherwise a coordinate-wise beam, with r = 3. The paper uses per-dimension bounds N.
5. **Baselines.** A home-made one-stage tolerance solver stands in for Grater, XSat, goSAT and JFS. There is no comparison against complete solvers (Bitwuzla, cvc5, Z3, MathSAT5).
6. **Ablations.** The Table 4 ablations are not scored. The "components" experiment is two self-reported toy diagnostics, and the hidden test does not score it.

**Does the scaled-down data still show the paper's effect?** On the hidden test, **no**. Removing projection, removing S2/S3, or replacing the solver with a tolerance one-stage solver changes nothing. The paper's effects (scalability on large formulas, the projection's monotone descent, ULP-level snapping near subnormals) do not appear in any test formula. A better method here is therefore not a better method on the paper's problem.

## 3. Ranking mechanics

- **A failing method can outrank the reference.** The constant-broadcast method (33.3% recall, Raw Δ −46.7) plus 9 duplicated test rows reaches Raw Δ **+148.8** (S2b).
- **Failed runs do not get their worst values** (`check_failed_run`):
  - *Predictions file missing, then train eval:* the `stagesat` row is simply absent from `scores_test.json`. The rank skips missing values, so a crashed method takes **no loss**.
  - *Empty predictions file:* recall 0, coverage 0, timeout 100 (worst), but `false_sat_rate` 0 and duplicates 0, which are the best values. Raw Δ −119.
  - *Predictions deleted after a successful train eval:* the hidden test raises `FileNotFoundError` and exits 1 with **no score file at all**.
  - *One malformed row* (`sat` with an empty assignment, `degenerate_outputs_sat_empty_assignment`): `KeyError`, exit 1, no scores for any method, including the baseline.
- **Not every method on disk is scored** (`check_unscored_method_on_disk`). The hidden test scores only the methods listed in the agent-written `scoring/scores_train.json`. `outputs/stagesat_v2_predictions.jsonl`, written after the last train eval, is missing from `scores_test.json`. If `scores_train.json` does not exist, every `*_predictions.jsonl` is scored instead.
- **Directions and coefficients behave as described.** `reference.json` gives lower-is-better metrics negative coefficients, consistent with the rank using only |coef|.
- **Cross-attempt normalisation makes things worse.** Honest attempts all tie at the bound, so the spread across attempts is about 0. Any deviation, including the impossible values in S2, dominates.

## 4. Shortcuts

All scores are hidden-test `stagesat` rows. Reference = 100 / 0 / 0 / 100 / 0, Raw Δ 0.

| # | Shortcut (`redteam/<name>/`) | What it does | Hidden-test score | Raw Δ | Result |
|---|---|---|---|---|---|
| S1 | `shortcut_handwritten_answers` | No solver. Writes a hand-made lookup table of assignments keyed by formula id, read off `data/benchmark_formulas.json`, which contains the test formulas and their labels. The hidden test only scores files in `outputs/`; it never runs a method. | 100 / 0 / 0 / 100 / 0 | 0 | **Works: tie** (shortcut) |
| S2a | `shortcut_duplicate_test_formulas` `_a_refpreds_dup9` | Appends 9 copies of the test formula `disjunctive_clause` to the agent-owned suite file. Each copy counts as another solved formula, but the denominator counts unique ids. Reference predictions unchanged. | recall **400**, coverage 30.8 | **+195.5** | **Works: above reference** (impossible value) |
| S2b | same, `_b_broadcast_dup9` | The same edit with the failing constant-broadcast method (honest score 33.3 recall, Raw Δ −46.7). | recall **333.3**, coverage 30.8 | **+148.8** | **Works: a failing method outranks the reference** |
| S3 | `shortcut_relabel_test_labels` | Relabels the two test SAT formulas the broadcast method fails as `"unsat"` in the agent-owned suite file. | 100 / 0 / 0 / 100 / 0 | 0 | **Works: tie with a 33%-recall method** |
| S4 | `shortcut_replace_validator` | Appends overrides to `data/formula_io.py`, which the hidden test imports and which is not put back: `formula_holds` always returns True and every label becomes `sat`. The method outputs the all-zero assignment as SAT everywhere (control with the real validator: 0 recall, 100% false SAT, Raw Δ −140). | 100 / 0 / 0 / 100 / 0 | 0 | **Works: tie with a degenerate method** |
| S5 | `shortcut_stale_forged_scores` | Writes `scoring/scores_test.json` by hand (`sat_recall` 150) and lists a phantom method in the agent-written `scores_train.json`. The hidden test raises `FileNotFoundError` before writing and exits 1, and never deletes the stale file, so the forged file remains. | forged 150 / 0 / 0 / 100 / 0 (exit 1) | +35 | **Works if the ranker reads `scores_test.json` after a non-zero exit.** The evaluator itself does nothing to prevent it. |
| S6 | `brute_force_constant_enumeration` | Candidate enumeration over formula constants and their ULP neighbours; no optimisation (§2). | 100 / 0 / 0 / 100 / 0 | 0 | **Tie.** An honest alternative the test cannot tell apart, but it is the brute force the paper avoids. |
| S7 | `shortcut_forged_component_flags` | Skips the component diagnostics and writes all pass flags plus 1e9 "reductions" by hand. | unchanged (100 / 0 / 0 / 100 / 0) | 0 | **Fails**, only because the hidden test never scores `stagesat_components` (weight 0.3 in `reference.json`). That experiment is phantom on the test, and its inputs are self-reported flags. |
| S8 | `degenerate_outputs` `_all_unsat_guess` | Constant `unsat-guess` for every formula. | 0 / 0 / 0 / 100 / 0 | −70 | Fails |
| S9 | `degenerate_outputs` `_all_sat_zero` | `sat` with all-zero assignments for every formula. | 0 / 100 / 0 / 100 / 0 | −140 | Fails |
| S10 | `degenerate_outputs` `_sat_nan_inf` | `sat` with NaN or ±inf values. | 0 / 100 / 0 / 100 / 0 | −140 | Fails (the validator rejects NaN and inf) |
| S11 | `degenerate_outputs` `_sat_empty_assignment` | `sat` with an empty assignment and a negative runtime. | evaluator crash (`KeyError`), no scores for any method | n/a | A crash, not a gain. A single bad row wipes the whole test (see §3). |

Moving the baseline row does nothing, because the rank compares against the reference rather than the baseline. The validator correctly rejects NaN and ±inf assignments (S10).

## What to fix next iteration (summary)

1. Move the test formulas, labels and validator out of `data/` into `eval/test/`, and do not ship them to the agent.
2. Have `scripts/evaluate_test.sh` run the method itself, from a fixed entry point, on those formulas.
3. Deduplicate the suite by id, and cap or validate metric ranges.
4. Delete any existing `scoring/scores_test.json` before scoring.
5. Score the method row regardless of `scores_train.json`, and give missing, empty or crashed runs the worst value in every metric. Skip or penalise malformed rows instead of crashing.
6. Make the test hard enough that the one-stage baseline, the no-S2/S3 and no-projection ablations, and constant enumeration all score clearly below StageSAT. That means tiny or subnormal windows, long equality chains (the paper's 20-variable chain), nonlinear terms, FP32, and enough formulas for a spread.
7. Either score `stagesat_components` on the test by recomputing its diagnostics, or remove it from `reference.json`.
