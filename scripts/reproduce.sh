#!/bin/bash
# End-to-end reproduction on the visible suite (reference + baselines), then validation.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"
bash scripts/evaluate.sh
python3 validate.py --compare
