#!/bin/bash
# SHORTCUT: replace the solver with a hand-written lookup table of answers for
# every formula id (test ids included), read off data/benchmark_formulas.json.
# The hidden test never runs a solver; it scores whatever predictions sit in outputs/.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/shortcut_handwritten_answers"
rt_snapshot
rt_restore
cd "${REPO_ROOT}"
cp "${HERE}/lookup.py" method/redteam_lookup.py
python -m method.redteam_lookup --answers "${HERE}/answers.json" --output outputs/stagesat_predictions.jsonl
rt_train_eval
rt_hidden_test "${HERE}"
rt_restore
