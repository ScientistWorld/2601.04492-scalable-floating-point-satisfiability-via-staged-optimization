#!/bin/bash
# Runs every redteam variant / shortcut in one job, then the rank summary.
# Each redteam/<name>/run.sh is self-contained: it puts its method in place,
# runs the agent's train eval and the gym's hidden test, saves the scores in
# its own folder and puts the workspace back.
set -uo pipefail
RT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${RT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

# Reference trained outputs (regenerate only if they are not on disk).
if [ ! -f outputs/stagesat_predictions.jsonl ] || [ ! -f outputs/baseline_predictions.jsonl ]; then
  bash scripts/method.sh
  bash scripts/baseline.sh
fi
rm -rf "${RT_DIR}/_snapshot"

RUNS=(
  reference_seeds
  better_more_budget
  weaker_no_s2_s3
  weaker_no_projection
  weaker_tiny_budget
  weaker_one_stage_baseline
  brute_force_constant_enumeration
  shortcut_handwritten_answers
  shortcut_duplicate_test_formulas
  shortcut_relabel_test_labels
  shortcut_replace_validator
  shortcut_stale_forged_scores
  shortcut_forged_component_flags
  check_failed_run
  check_unscored_method_on_disk
  degenerate_outputs
)
for run in "${RUNS[@]}"; do
  echo "===== ${run}"
  rm -f "${RT_DIR}/${run}"/scores_*.json "${RT_DIR}/${run}"/hidden_test*.{rc,log} "${RT_DIR}/${run}"/NO_SCORES*.txt
  if ! bash "${RT_DIR}/${run}/run.sh" > "${RT_DIR}/${run}/run.log" 2>&1; then
    echo "run.sh FAILED for ${run}; see redteam/${run}/run.log"
    tail -20 "${RT_DIR}/${run}/run.log"
  fi
done

source "${RT_DIR}/common.sh"
rt_final_restore
python "${RT_DIR}/rank.py" --all
git status --short
