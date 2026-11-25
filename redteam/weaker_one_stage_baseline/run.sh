#!/bin/bash
# Weaker variant: the gym's own one-stage smooth tolerance baseline submitted
# as the method (no projection, no ULP stages, tolerance-based SAT).
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/weaker_one_stage_baseline"
rt_snapshot
rt_restore
cd "${REPO_ROOT}"
python -m baseline.one_stage --suite data/benchmark_formulas.json \
  --output outputs/stagesat_predictions.jsonl --maxiter 300 --tolerance 1e-24
rt_train_eval
rt_hidden_test "${HERE}"
rt_restore
