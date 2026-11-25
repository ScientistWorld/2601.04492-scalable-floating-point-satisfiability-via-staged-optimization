#!/bin/bash
# Reproduction scores on the visible suite: same harness as the train split,
# written to scoring/scores.json.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"
exec python3 -I "${REPO_ROOT}/eval/train/evaluate.py" --scores "${REPO_ROOT}/scoring/scores.json" "$@"
