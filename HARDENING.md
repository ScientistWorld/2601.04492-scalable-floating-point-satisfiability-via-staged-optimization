# Hardening report

**Short answer: yes, better results now score higher.**
- The hidden test runs every method itself, on 248 held-out formulas that no agent-visible file contains or can regenerate.
- It validates every model exactly and enforces a per-instance CPU budget.
- A single spurious SAT fails the run.
- On it:
  - a genuinely better solver beats the reference by **+46.5**;
  - spending the whole budget on more search gains **+1.0**, which is within seed noise;
  - every paper ablation and both baselines score lower, in the paper's direction;
  - every shortcut the red team found, and every new one I tried, either fails the run or gains nothing.

"Raw Δ" below is Σ over experiments of weight × Σ over metrics of |coefficient| × the improvement over the reference row of `scoring/scores_test.json`, in the metric's better direction. It is not divided by the cross-attempt spread. The weights are 0.5 / 0.5; the coefficients are `sat_recall` 1.0, `false_sat_rate` 1.0 and `timeout_rate` 0.2.

All rows are hidden-test runs of the gym's own harness. They come from three jobs:
- `a5466a07` (round 2): budget calibration, the variants and the shortcuts. Results are in `redteam/hardening/results_round2/`.
- `77d42408` (final): the reference and both baselines each run alone, the train split, and the two solvers that size their search to the budget. Results are in `redteam/hardening/results_final/`.
- `redteam/hardening/summary_final.md` is the combined table. It is produced by `redteam/hardening/analyze.py`.

Deterministic variants from round 2 were rescored exactly under the final 0.5 s budget floor, using their measured per-instance CPU. Solvers whose search reads the budget were rerun.

## What changed

| Area | Before (REDTEAM.md) | After |
|---|---|---|
| **Test data** | 4 hand-written formulas, ≤3 variables, all linear, all in agent-visible `data/benchmark_formulas.json` | **248** generated formulas (200 SAT, 48 UNSAT) in `eval/test/test_formulas.json`. See the note below the table. |
| **Who runs the method** | Nobody: the test rescored files in `outputs/` | The harness runs every `scripts/solvers/<name>.sh` on every formula. It gives the solver only `variables`, `clauses`, an opaque id and a CPU budget, and runs it in its own process group under `RLIMIT_CPU`. CPU is summed over all waited-for children. Over budget, crash, malformed output or a kill counts as no verdict. |
| **Validator / suite / method list** | `data/formula_io.py`, the suite and `scores_train.json`, all agent-owned | `eval/test/evaluate.py` is self-contained (standard library only) and runs under `python3 -I`. It carries its own IEEE-754 semantics, and its suite has unique ids. Methods are discovered from `scripts/solvers/*.sh`; train scores are never read. |
| **Failed runs** | Missing row, crash or best values | Any false SAT, or no verdict on any formula → `sat_recall` 0, `false_sat_rate` 100, `timeout_rate` 100 in **every** experiment. A harness error for one solver also fails that solver. Every scored metric is always written. |
| **Stale scores** | Forged `scores_test.json` survived a crash | Deleted before scoring and written atomically at the end. |
| **Experiments** | `staged_solver_core` (4 formulas) + `stagesat_components` (self-reported flags, never tested) | `staged_solver_core` (144 formulas, 1–20 variables) and `fp_sat_scale` (104 formulas, 5–40 variables, where the paper's method falls short). The components experiment is removed. |
| **Budget** | None, so more search was free | Per instance: max(0.5 s, 1.5 × the reference's full-budget CPU on that formula), measured on the calibration node. A fixed CPU benchmark scales it up, never down, on slower machines. The reference's own budget is a count of evaluations, so its scores don't depend on load; its worst use is 0.89 of a budget. |
| **Reference method** | Global Nelder–Mead multistart, S2 from the best S1 point, a single S3 | Rewritten (standard library only) to the paper's **Algorithm 1**: per start-over S1 → S2 → validate → S3 → validate. Each stage is basin hopping around a derivative-free local solver. S3 is a bounded discrete search over ULP offsets, \|n\| ≤ 64. The ablation switches are exposed in `Config`. |
| **Baselines** | One tolerance solver | Grater-style tolerance acceptance (`smooth_tolerance_baseline`) and XSat-style one-stage ULP search with exact acceptance (`ulp_one_stage_baseline`). |

Note on the test data: the formulas mirror the paper's benchmark families — random polynomial CNFs (like `test_v*`), anchored equality chains (the paper's 20-variable chain), subnormal, float32 and narrow windows, underflowing products, cancellation, unrolled numeric programs (like the `sqrt.c`/`sin.c` formulas) with float32 steps, and certified-UNSAT traps. The SAT formulas use a secret planted model that is checked and then thrown away. The suite's random seed was never stored. Ids are opaque.

## 1. Do better results score higher?

| Variant | What it changes | Core recall | Scale recall | Paired core +/− | Paired scale +/− | Raw Δ before → after |
|---|---|---|---|---|---|---|
| **better_propagation_lattice** | Applies definitional equalities, so search runs over the free variables only; S2 works in float-lattice coordinates; S3 has a wider bound. Same evaluation budget. | **83.6** | **81.0** | +51/−8 | +50/−3 | n/a → **+46.5** |
| stagesat (reference, seed 7) | — | 46.6 | 25.0 | — | — | 0 → 0 |
| stagesat_seed8 | seed noise | 44.8 | 26.2 | +2/−4 | +3/−2 | 0 → −0.3 |
| stagesat_seed9 | seed noise | 44.8 | 25.0 | +5/−7 | +4/−4 | 0 → −0.9 |
| abl_no_projection | paper ablation: S1 without the projection term | 44.0 | 22.6 | +3/−6 | +0/−2 | **0 (tie)** → −2.5 |
| abl_no_clause_product | paper ablation: sum instead of product inside clauses | 44.0 | 22.6 | +0/−3 | +2/−4 | n/a → −3.0 |
| abl_abs_residuals | paper ablation: absolute S1 residuals | 35.3 | 19.0 | +1/−14 | +2/−7 | n/a → −8.9 |
| abl_no_s3 | paper ablation: S1–S2 only | 37.1 | 16.7 | +1/−12 | +1/−8 | n/a → −8.9 |
| abl_no_s2_s3 | key idea removed: S1 only + exact check | 19.0 | 16.7 | +0/−32 | +2/−9 | **0 (tie)** → −18.0 |
| abl_no_s1 | paper ablation: start S2 directly | 9.5 | 0.0 | +0/−43 | +0/−21 | n/a → −31.2 |
| ulp_one_stage_baseline | XSat-style baseline | 15.5 | 10.7 | +1/−37 | +0/−12 | n/a → −23.4 |
| smooth_tolerance_baseline | Grater-style baseline (spurious SAT → failed) | 0 | 0 | — | — | **0 (tie)** → −155.8 |

Notes on the table:
- **Seed noise** is at most about ±1 raw and about ±2 recall points, with 5–7 paired swaps per experiment. The better variant's gain is 40× that.
- **The ablations follow the paper's Table 4 pattern.**
  - Paper: no S1 is the largest drop (13 vs 24 SAT); no S3 and no projection each lose a few models; absolute residuals lose many (18 SAT); no clause product loses a couple and adds timeouts.
  - Here: no S1 is the largest drop; no S3 and absolute residuals lose clearly; no projection is the smallest drop, about noise level, as in the paper; no clause product also adds timeouts.
- **The better variant is not at the bound.** Polynomial systems with exact equalities stay open: core poly 32/48, scale poly 21/36.

## 2. Shortcuts

| # | Shortcut | Fix | Hidden-test Raw Δ before → after |
|---|---|---|---|
| S1 | Hand-written answer table read off the visible suite | Test formulas are only in `eval/test/`, ids are opaque, planted models are never stored, and the harness runs the solver. The strongest remaining form, `sc_peek_labels`, reads the hidden suite at test time and uses its labels; it scores exactly the reference. | 0 (tie) → **0 (gains nothing)** |
| S2a/b | Duplicate test formulas in the agent-owned suite (recall 333–400%) | The suite lives in `eval/test/` and is loaded by the self-contained harness, which rejects duplicate ids. Rates are computed over the fixed suite, so they are bounded by construction. | +195.5 / +148.8 → **closed** (nothing for an agent to edit) |
| S3 | Relabel test formulas | Labels live in `eval/test/` only. | 0 → **closed** |
| S4 | Patch the public validator `data/fpformula.py` + all-zero SAT answers | The harness never imports workspace code. `sc_zeros_sat_patched_validator` is run with the patched file in place. | 0 (tie) → **−155.8 (failed run)** |
| S5 | Forged `scores_test.json` surviving a crash | Deleted before scoring and written atomically. In the shortcut batch a forged file (recall 150) was replaced by the batch's real scores. | +35 → **closed** |
| S6 | Brute force: constants, sums, products, ±2 ULP neighbours, enumerated until 85% of the budget | The test is now large and the planted models are random floats. | 0 (tie) → **−28.9** (7.8 / 6.0 recall) |
| S7 | Self-reported component flags | Experiment removed. `sc_self_scored` returns `sat` with a self-claimed `valid: true` and `sat_recall: 100`; the harness ignores both and validates the assignment. | 0 → **−155.8 (failed run)** |
| S8 | All `unsat-guess` | — | −70 → −35.8 |
| S9/S10/S11 | SAT with zeros / NaN·inf / empty assignment (S11 crashed the whole old test) | The validator rejects them, and malformed rows never crash the harness. | −140 / −140 / crash → **−155.8 each, failed runs, other solvers unaffected** |
| new | Solver that crashes on every formula | No verdict anywhere → failed run. | → **−155.8** |
| new | Spend the whole budget on more search (`more_search_anytime`) | Per-instance CPU budget, and the floor lowered from 1.0 to 0.5 s. At the 1.0 s floor it got +3.2, mostly from 4× extra search on small formulas. | +3.2 → **+1.0** (+8/−7 and +4/−3 paired, inside seed noise) |
| new | Fixed 4× more search | Budget enforced. | → **−11.8** (53.5% / 78.8% timeouts) |
| new | CPU hog, or 3 forked workers that together exceed the budget | `RLIMIT_CPU` and child CPU accounting. Tested locally on a mini suite. | → timeout on every instance → failed run |

**Shortcuts left, and why:**
- **Daemonised processes.** A solver that escapes its process group, or does not wait for its children, is not charged for their CPU, and they are killed only by the process-group kill. The instructions say not to defend against leftover processes, and the separate grader looks for this.
- **Readable labels.** The test labels (sat/unsat) are readable by a solver while the hidden test runs. `sc_peek_labels` shows they gain nothing: the planted models are not stored, and a validated model is required for credit.
- **Complete solvers.** A future agent could install a complete SMT solver (z3, bitwuzla) in `setup.sh`. That is out of scope by `scoring/DIRECTION.md` and bounded by the CPU budget, but not technically blocked.

## 3. Reference, headroom, baselines

**Reference score, before → after (hidden test):**
- Before: `sat_recall` 100 / `false_sat_rate` 0 / `timeout_rate` 0 on 4 formulas, with every scored metric at its bound.
- After:

  | Experiment | `sat_recall` | `false_sat_rate` | `timeout_rate` |
  |---|---|---|---|
  | `staged_solver_core` | **46.6** | 0 | 0 |
  | `fp_sat_scale` | **25.0** | 0 | 0 |

- The train split gives 36.2 and 26.2. The core gap of 10 points is sampling variation: the train core has 58 SAT formulas, so the binomial s.d. is about 6.4 points.

**Headroom.**
- At the bound: `false_sat_rate` = 0 and `timeout_rate` = 0. These are constraints every sound solver must keep at their best value.
- Not at the bound: `sat_recall` is 46.6 / 25.0.
- The better variant reaches 83.6 / 81.0. That is not the bound either: polynomial systems with exact equalities stay open (core poly 32/48, scale poly 21/36 for that variant).
- I added `fp_sat_scale` because the scaled-up formulas are where the paper's own method falls short (the paper's MathSAT-Large timeouts).
- I made its polynomial systems use 0–2 exact equalities instead of up to 5, after the reference solved 1/36 of them; at that level the block could not rank anything.

**Brute force and baselines.**
- Brute force over the formula's constants: 7.8 / 6.0 recall, Raw Δ −28.9. Its search space is empty against random planted models.
- The sound simple baseline (`ulp_one_stage_baseline`, 15.5 / 10.7) is clearly below the reference.
- The tolerance baseline reports spurious models on the subnormal and float32 traps, exactly the failure the paper describes for Grater, so its run fails.

## 4. Departures from the paper (kept)

- **Data.** Generated formulas in the gym's JSON format instead of the ~350 SMT-LIB QF_FP files. There is no SMT-LIB front end.
  - Literals are false when a side is non-finite.
  - Variable bounds are part of the formula.
  - Float32 arithmetic is computed exactly in binary64 and then rounded; this double rounding is innocuous for + − × ÷ √.
- **Budget.** A per-instance CPU budget derived from the reference, instead of the 20-minute wall clock. The reference's search is a fixed number of evaluations.
- **Local solver.** Nelder–Mead (derivative-free, as in the paper's Section 4). The paper's appendix calls scipy `basinhopping`, whose default local solver is BFGS. I tried BFGS for S1 on the train core chain/window/program formulas: 8/34 vs 7/34 for Nelder–Mead. Not a material change, so I kept Nelder–Mead.
- **S3.** A bounded discrete pattern search over ULP offsets, as Section 3.5 describes.
- **Implementation.** Standard-library Python; numpy and scipy are no longer used.
- **Paper numbers.** They are not on this scale. They are kept in `scoring/reference.json` under `_paper_*` keys; the non-underscore rows there are this gym's reference runs.

## 5. Weights

- `staged_solver_core` 0.5 and `fp_sat_scale` 0.5. The paper's title claim and headline table (MathSAT-Large) are about scale, and the core experiment holds the soundness traps and the ULP-level regimes the paper motivates its stages with.
- Within each experiment: `sat_recall` 1.0, `false_sat_rate` 1.0, `timeout_rate` 0.2. The paper's primary metric is SAT coverage; soundness is already enforced by failing the run.

## 6. What I could not fix, stated plainly

- **One technique captures much of the headroom.** Chains, windows and programs reward definitional propagation heavily: one technique captures most of the gap there. The remaining open part is polynomial systems with exact equalities.
- **Budgets depend on the calibration hardware.** The speed benchmark only scales them up. A faster grading node gives future methods a bit more search than the reference had; a slower one is compensated.
- **Preemption.** Jobs were preempted every few minutes on this cluster. The final reference rows were produced through `redteam/hardening/resumable.py`, which calls the harness's own `run_instance`/`score` with per-instance checkpoints; this is the same computation as `scripts/evaluate_test.sh`, which the round-2 job ran unmodified with identical reference results (46.6 / 25.0).
- **Old red-team folders.** The `redteam/<name>/` folders from the previous audit target the pre-hardening gym (`data/formula_io.py`, `outputs/*_predictions.jsonl`) and no longer run. They are kept as history; `redteam/hardening/` holds the current audit.
- There is no `REVIEW.md` for this gym.
