#!/bin/bash
set -euo pipefail

cd /home/user
python -m eval.evaluate \
  --suite data/benchmark_formulas.json \
  --stagesat outputs/stagesat_predictions.jsonl \
  --baseline outputs/baseline_predictions.jsonl \
  --components outputs/component_diagnostics.json \
  --scores scoring/scores.json
