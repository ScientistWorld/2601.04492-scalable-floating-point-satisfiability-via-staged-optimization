#!/bin/bash
# Score the two baselines on the train split.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec bash "${REPO_ROOT}/scripts/evaluate_train.sh" --solver smooth_tolerance_baseline --solver ulp_one_stage_baseline \
  --scores "${REPO_ROOT}/outputs/baseline_scores_train.json"
