#!/bin/bash
# Reference StageSAT rerun with 3 seeds (7 = the gym's default, 8, 9).
# Each seed: rerun the method as method.sh does, the agent's train eval, then the hidden test.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/reference_seeds"
rt_snapshot
for seed in 7 8 9; do
  rt_restore
  cd "${REPO_ROOT}"
  python -m method.stagesat --suite data/benchmark_formulas.json \
    --output outputs/stagesat_predictions.jsonl --maxiter 300 --s3-radius 3 --seed "${seed}"
  python -m method.diagnostics --output outputs/component_diagnostics.json
  rt_train_eval
  rt_hidden_test "${HERE}" "_seed${seed}"
done
rt_restore
