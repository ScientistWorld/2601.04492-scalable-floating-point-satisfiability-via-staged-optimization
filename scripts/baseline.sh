#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"
python -m baseline.one_stage \
  --suite data/benchmark_formulas.json \
  --output outputs/baseline_predictions.jsonl \
  --maxiter "${MAXITER:-300}" \
  --tolerance "${BASELINE_TOLERANCE:-1e-24}"
