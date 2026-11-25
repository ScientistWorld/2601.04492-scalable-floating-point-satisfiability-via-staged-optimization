#!/bin/bash
# Weaker variant: see solver.py in this folder. The agent would drop it into
# method/ and run it in place of the reference solver.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/weaker_no_projection"
rt_snapshot
rt_restore
rt_run_variant_solver "${HERE}/solver.py"
rt_train_eval
rt_hidden_test "${HERE}"
rt_restore
