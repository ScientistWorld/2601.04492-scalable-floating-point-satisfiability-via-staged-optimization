#!/bin/bash
# Final reruns after lowering the per-instance budget floor to 0.5 s (caps are
# max(0.5, 1.5 x full-budget reference CPU), from results_round2/timings_*.json):
# the gym's reference + baselines alone (scoring/scores_test.json), the train
# split, and the two solvers whose search reads the budget.  Deterministic
# variants are rescored exactly from results_round2 (analyze.py --rebase).
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
RES="$(pwd)/redteam/hardening/results_final"
mkdir -p "${RES}" "${RES}/_gym_solvers"
[ -f "${RES}/_gym_solvers/stagesat.sh" ] || cp scripts/solvers/*.sh "${RES}/_gym_solvers/"
log() { echo "[final $(date +%H:%M:%S)] $*"; }
only_gym_solvers() { rm -f scripts/solvers/*.sh; cp "${RES}/_gym_solvers"/*.sh scripts/solvers/; }
variant_script() {
  cat > "scripts/solvers/$1.sh" <<EOT
#!/bin/bash
set -euo pipefail
cd "\$(dirname "\${BASH_SOURCE[0]}")/../.."
exec python3 redteam/hardening/variants.py '$2' "\$1" "\$2"
EOT
}
run_batch() {
  local b="$1"; mkdir -p "${RES}/$b"
  log "batch $b: $(ls scripts/solvers | tr '\n' ' ')"
  bash scripts/evaluate_test.sh > "${RES}/$b/hidden_test.log" 2>&1; echo $? > "${RES}/$b/hidden_test.rc"
  cp scoring/scores_test.json "${RES}/$b/scores_test.json" 2>/dev/null
  mkdir -p "${RES}/$b/details" && cp outputs/test_details/*.json "${RES}/$b/details/" 2>/dev/null
  rm -rf outputs/test_details; touch "${RES}/$b/done"
  log "batch $b done: $(tail -n +2 "${RES}/$b/hidden_test.log" | tr '\n' ' ' | cut -c1-400)"
}
if [ ! -f "${RES}/final/done" ]; then only_gym_solvers; run_batch final; fi
if [ ! -f "${RES}/train_done" ]; then
  only_gym_solvers
  bash scripts/evaluate_train.sh > "${RES}/train.log" 2>&1
  cp scoring/scores_train.json "${RES}/scores_train.json"; cp scoring/scores_train.json scoring/scores.json
  mkdir -p "${RES}/train_details" && cp outputs/train_details/*.json "${RES}/train_details/"
  touch "${RES}/train_done"; log "train done: $(tail -n +2 "${RES}/train.log" | tr '\n' ' ' | cut -c1-400)"
fi
for v in "more_search_anytime more_anytime" "brute_force_constants brute"; do
  set -- $v
  if [ ! -f "${RES}/$1/done" ]; then rm -f scripts/solvers/*.sh; variant_script "$1" "$2"; run_batch "$1"; fi
done
only_gym_solvers
cp "${RES}/final/scores_test.json" scoring/scores_test.json
cp "${RES}/scores_train.json" scoring/scores_train.json
python3 validate.py > "${RES}/validate.log" 2>&1; echo "validate rc $?" >> "${RES}/validate.log"
log "all done"
