Stage 2 train/test evaluation design pass

Checked:
- Compared scripts/evaluate_train.sh and scripts/evaluate_test.sh. The train script invokes eval.train.evaluate and writes scoring/scores_train.json; the test script invokes eval.test.evaluate and writes scoring/scores_test.json.
- Checked that both slices discover prediction artifacts from outputs/*_predictions.jsonl instead of hardcoding a single method name.
- Checked that eval/train and eval/test do not import each other. Both import only neutral data utilities.
- Checked for paper-agreement metric names in scoring/reference.json. I did not find any nonzero metric whose floor is matching a published number.
- Confirmed scoring/scores_train.json and scoring/scores_test.json are absent.
- Ran bash -n on scripts/evaluate_train.sh and scripts/evaluate_test.sh.

Changed:
- Added prediction_coverage_rate, prediction_coverage_count, and duplicate_prediction_count to both train and test evaluators. These make artifact gaming visible: a method that omits hard formulas, emits partial outputs, or duplicates rows no longer only shows up indirectly as a timeout.
- Added a top-level slice marker to emitted split score files: "train" for eval/train and "test" for eval/test.
- Added the new coverage/duplicate metrics to scoring/reference.json with nonzero coefficients for coverage and duplicate penalties.
- Added required higher_is_better, coefficient, and description fields for every metric entry in scoring/reference.json.

Runtime/design concerns for the next runner iteration:
- I did not run the evaluators or generate score files by instruction. The runner should verify that the new metric keys appear in both scoring/scores_train.json and scoring/scores_test.json.
- jq is not installed in this environment, so I inspected reference.json directly rather than validating it with jq.
- The held-out test formula IDs are still drawn from data/benchmark_formulas.json, which is visible outside eval/test. This keeps test evaluation lightweight because it can rescore existing prediction artifacts, but it means the test data itself is not perfectly hidden from a future agent. A stronger future design would need a way for final methods to produce predictions for hidden formulas without exposing those formulas during train-side development.
- The component diagnostic experiment is the same in train and test. It is useful as a constraint check but weak as an anti-shortcut split; the core formula split now carries most of the train/test shortcut-detection burden.
