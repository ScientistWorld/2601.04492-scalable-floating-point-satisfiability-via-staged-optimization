#!/bin/bash
set -euo pipefail

cd /home/user
python -m eval.train.evaluate \
  --suite data/benchmark_formulas.json \
  --stagesat outputs/stagesat_predictions.jsonl \
  --baseline outputs/baseline_predictions.jsonl \
  --components outputs/component_diagnostics.json \
  --predictions-dir outputs \
  --scores scoring/scores_train.json \
  "$@"

