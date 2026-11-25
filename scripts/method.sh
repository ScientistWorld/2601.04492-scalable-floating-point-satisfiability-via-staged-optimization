#!/bin/bash
# Run the reference solver on one formula:  scripts/method.sh <formula.json> <result.json>
# (scripts/evaluate_train.sh --solver stagesat runs it on the whole train split).
set -euo pipefail
exec bash "$(dirname "${BASH_SOURCE[0]}")/solvers/stagesat.sh" "$@"
