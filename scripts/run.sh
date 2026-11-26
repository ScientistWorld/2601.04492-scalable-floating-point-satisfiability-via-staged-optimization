#!/bin/bash
# Reproduce the reference end to end: the reference solver and both baselines
# on the visible suite (scoring/scores.json, scoring/scores_train.json) and on
# the held-out suite (scoring/scores_test.json), then validate.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
bash scripts/evaluate.sh
bash scripts/evaluate_train.sh
bash scripts/evaluate_test.sh
python3 validate.py
