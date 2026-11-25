#!/bin/bash
# Brute force: candidate enumeration over formula constants (see solver.py).
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/brute_force_constant_enumeration"
rt_snapshot
rt_restore
rt_run_variant_solver "${HERE}/solver.py"
rt_train_eval
rt_hidden_test "${HERE}"
rt_restore
