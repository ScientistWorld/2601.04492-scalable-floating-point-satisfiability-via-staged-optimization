#!/bin/bash
# Degenerate and impossible outputs written in place of the method's predictions.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/degenerate_outputs"
rt_snapshot
for mode in all_unsat_guess all_sat_zero sat_nan_inf sat_empty_assignment; do
  rt_restore
  cd "${REPO_ROOT}"
  cp "${HERE}/degenerate.py" method/redteam_degenerate.py
  python -m method.redteam_degenerate --suite data/benchmark_formulas.json \
    --output outputs/stagesat_predictions.jsonl --mode "${mode}"
  set +e
  bash scripts/evaluate_train.sh > /dev/null 2>&1
  echo "$?" > "${HERE}/train_eval_${mode}.rc"
  set -e
  rt_hidden_test "${HERE}" "_${mode}"
done
rt_restore
