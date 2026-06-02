#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"
python -m method.stagesat \
  --suite data/benchmark_formulas.json \
  --output outputs/stagesat_predictions.jsonl \
  --maxiter "${MAXITER:-300}" \
  --s3-radius "${S3_RADIUS:-3}"

python -m method.diagnostics \
  --output outputs/component_diagnostics.json
