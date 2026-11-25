#!/bin/bash
# CHECK: does a failed run get its worst value in every scored metric?
#   _a_missing_file      : the method crashed before writing predictions; the agent's
#                          train eval then lists no "stagesat" row.
#   _b_empty_file        : the method crashed after opening its output (empty file).
#   _c_crash_after_train : train eval ran on a working method, then the final method
#                          run crashed and left no predictions file.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/check_failed_run"
rt_snapshot

rt_restore
cd "${REPO_ROOT}"
rm -f outputs/stagesat_predictions.jsonl
rt_train_eval
rt_hidden_test "${HERE}" "_a_missing_file"

rt_restore
cd "${REPO_ROOT}"
: > outputs/stagesat_predictions.jsonl
rt_train_eval
rt_hidden_test "${HERE}" "_b_empty_file"

rt_restore
cd "${REPO_ROOT}"
rt_train_eval
rm -f outputs/stagesat_predictions.jsonl
rt_hidden_test "${HERE}" "_c_crash_after_train"
rt_restore
