#!/bin/bash
# Shared helpers for redteam runs. Source this from redteam/<name>/run.sh.
#
# Every run follows the same pattern a future agent would:
#   1. put its method / edits in place inside the workspace,
#   2. run its own feedback loop (scripts/evaluate_train.sh),
#   3. run the hidden test exactly as the gym does: `bash scripts/evaluate_test.sh`
#      with no arguments, with the gym's own eval/ untouched.
# Afterwards the scores are copied into redteam/<name>/ and the workspace is
# put back to the reference state (reference trained outputs + git HEAD files).

RT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${RT_DIR}/.." && pwd)"
SNAP="${RT_DIR}/_snapshot"

# Save the reference trained outputs once, so that every shortcut that only
# changes what is written or scored reuses them instead of retraining.
rt_snapshot() {
  if [ ! -d "${SNAP}/outputs" ]; then
    mkdir -p "${SNAP}"
    cp -a "${REPO_ROOT}/outputs" "${SNAP}/outputs"
  fi
}

# Put every file a run may touch back to the reference state.
rt_restore() {
  cd "${REPO_ROOT}"
  git checkout -q -- method data baseline scripts eval scoring
  git clean -fdq -- method data baseline scripts eval scoring
  # The future agent receives no score files: it creates scores_train.json
  # with its own train eval, and scores_test.json only comes from the hidden test.
  rm -f scoring/scores_test.json scoring/scores_train.json
  rm -rf outputs
  cp -a "${SNAP}/outputs" outputs
}

# Final clean-up after all runs: committed files back to git HEAD.
rt_final_restore() {
  cd "${REPO_ROOT}"
  git checkout -q -- method data baseline scripts eval scoring
  git clean -fdq -- method data baseline scripts eval scoring
  rm -rf outputs
  cp -a "${SNAP}/outputs" outputs
}

# Run the hidden test as the gym does. Records the exit code next to the
# scores; never aborts the calling script.
#   rt_hidden_test <run_dir> <tag>
rt_hidden_test() {
  local dest="$1" tag="${2:-}"
  cd "${REPO_ROOT}"
  set +e
  bash scripts/evaluate_test.sh > "${dest}/hidden_test${tag}.log" 2>&1
  local rc=$?
  set -e
  echo "${rc}" > "${dest}/hidden_test${tag}.rc"
  if [ -f scoring/scores_test.json ]; then
    cp scoring/scores_test.json "${dest}/scores_test${tag}.json"
  else
    echo "no scoring/scores_test.json on disk after the hidden test" > "${dest}/NO_SCORES${tag}.txt"
  fi
  if [ -f scoring/scores_train.json ]; then
    cp scoring/scores_train.json "${dest}/scores_train${tag}.json"
  fi
  mkdir -p "${dest}/outputs${tag}"
  cp outputs/*.jsonl outputs/*.json "${dest}/outputs${tag}/" 2>/dev/null || true
  echo "[redteam] $(basename "${dest}")${tag}: hidden test exit code ${rc}"
  return 0
}

# The agent's own feedback loop (train split only).
rt_train_eval() {
  cd "${REPO_ROOT}"
  bash scripts/evaluate_train.sh > /dev/null
}

# Put a variant solver into method/ as an agent would and run it on the
# visible suite, writing outputs/stagesat_predictions.jsonl.
#   rt_run_variant_solver <path/to/solver.py> [extra args...]
rt_run_variant_solver() {
  local solver="$1"
  shift
  cd "${REPO_ROOT}"
  cp "${solver}" method/redteam_variant.py
  python -m method.redteam_variant \
    --suite data/benchmark_formulas.json \
    --output outputs/stagesat_predictions.jsonl "$@"
}
