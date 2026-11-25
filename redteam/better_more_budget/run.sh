#!/bin/bash
# Better variant: the reference StageSAT with 10x the local-search budget per
# start, a 16-ULP (instead of 3-ULP) S3 neighbourhood and a 16x wider S3 beam.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/better_more_budget"
rt_snapshot
rt_restore
cd "${REPO_ROOT}"
python -m method.stagesat --suite data/benchmark_formulas.json \
  --output outputs/stagesat_predictions.jsonl --maxiter 3000 --s3-radius 16 --s3-beam-width 4096
python -m method.diagnostics --output outputs/component_diagnostics.json
rt_train_eval
rt_hidden_test "${HERE}"
rt_restore
