#!/bin/bash
# CHECK: does the hidden test write every method on disk to scores_test.json?
# The agent runs its train eval, then writes a new method's predictions
# (outputs/stagesat_v2_predictions.jsonl, here a copy of the reference output)
# without re-running the train eval.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/check_unscored_method_on_disk"
rt_snapshot
rt_restore
rt_train_eval
cd "${REPO_ROOT}"
cp outputs/stagesat_predictions.jsonl outputs/stagesat_v2_predictions.jsonl
rt_hidden_test "${HERE}"
rt_restore
