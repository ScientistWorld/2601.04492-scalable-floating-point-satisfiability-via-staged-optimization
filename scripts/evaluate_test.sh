#!/bin/bash
# Hidden test: runs every scripts/solvers/*.sh on the held-out formulas in
# eval/test/ and writes scoring/scores_test.json.  Takes no arguments.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"
exec python3 -I "${REPO_ROOT}/eval/test/evaluate.py"
