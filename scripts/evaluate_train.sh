#!/bin/bash
# Train split: runs every scripts/solvers/*.sh on data/train_formulas.json and
# writes scoring/scores_train.json.  Optional: --solver NAME (repeatable).
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"
exec python3 -I "${REPO_ROOT}/eval/train/evaluate.py" "$@"
