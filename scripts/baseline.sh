#!/bin/bash
set -euo pipefail

cd /home/user
python -m baseline.one_stage \
  --suite data/benchmark_formulas.json \
  --output outputs/baseline_predictions.jsonl \
  --maxiter "${MAXITER:-300}" \
  --tolerance "${BASELINE_TOLERANCE:-1e-24}"
