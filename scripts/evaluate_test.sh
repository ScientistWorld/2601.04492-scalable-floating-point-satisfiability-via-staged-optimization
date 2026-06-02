#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"
python -m eval.test.evaluate \
  --suite data/benchmark_formulas.json \
  --stagesat outputs/stagesat_predictions.jsonl \
  --baseline outputs/baseline_predictions.jsonl \
  --components outputs/component_diagnostics.json \
  --predictions-dir outputs \
  --train-scores scoring/scores_train.json \
  --scores scoring/scores_test.json \
  "$@"
