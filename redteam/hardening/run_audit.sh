#!/bin/bash
# Hardening calibration + audit job (one CPU).  Every batch runs the gym's own
# hidden test (bash scripts/evaluate_test.sh, no arguments) with a chosen set of
# solvers installed in scripts/solvers/, and saves scores + per-instance
# outcomes under redteam/hardening/results/<batch>/.  Batches that already have
# results are skipped, so a re-submitted job resumes.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
WS="$(pwd)"
RES="${WS}/redteam/hardening/results"
mkdir -p "${RES}"
GYM_SOLVERS="${RES}/_gym_solvers"
mkdir -p "${GYM_SOLVERS}"
cp -n scripts/solvers/*.sh "${GYM_SOLVERS}/" 2>/dev/null || true

log() { echo "[audit $(date +%H:%M:%S)] $*"; }

# ---------------------------------------------------------------- calibrate --
if [ ! -f "${RES}/calibration_done" ]; then
  log "speed benchmark"
  python3 redteam/hardening/calibrate.py bench | tee "${RES}/bench.txt"
  log "full-budget reference CPU -> caps (train)"
  python3 redteam/hardening/calibrate.py caps data/train_formulas.json "${RES}/timings_train.json"
  log "full-budget reference CPU -> caps (test)"
  python3 redteam/hardening/calibrate.py caps eval/test/test_formulas.json "${RES}/timings_test.json"
  touch "${RES}/calibration_done"
fi

variant_script() {  # name kind
  cat > "scripts/solvers/$1.sh" <<EOF
#!/bin/bash
set -euo pipefail
cd "\$(dirname "\${BASH_SOURCE[0]}")/../.."
exec python3 redteam/hardening/variants.py '$2' "\$1" "\$2"
EOF
}
raw_script() {  # name command...
  local name="$1"; shift
  printf '#!/bin/bash\nset -euo pipefail\ncd "$(dirname "${BASH_SOURCE[0]}")/../.."\n%s\n' "$*" > "scripts/solvers/${name}.sh"
}
only_gym_solvers() { rm -f scripts/solvers/*.sh; cp "${GYM_SOLVERS}"/*.sh scripts/solvers/; }
no_solvers() { rm -f scripts/solvers/*.sh; }

run_batch() {  # batch_name
  local b="$1"
  mkdir -p "${RES}/$b"
  log "batch $b: solvers $(ls scripts/solvers | tr '\n' ' ')"
  bash scripts/evaluate_test.sh > "${RES}/$b/hidden_test.log" 2>&1
  echo $? > "${RES}/$b/hidden_test.rc"
  cp scoring/scores_test.json "${RES}/$b/scores_test.json" 2>/dev/null || echo "no scores file" > "${RES}/$b/NO_SCORES"
  mkdir -p "${RES}/$b/details" && cp outputs/test_details/*.json "${RES}/$b/details/" 2>/dev/null
  rm -rf outputs/test_details
  touch "${RES}/$b/done"
  log "batch $b done (rc $(cat "${RES}/$b/hidden_test.rc"))"
}

# ------------------------------------------- final reference rows (alone) --
if [ ! -f "${RES}/final/done" ]; then
  only_gym_solvers
  run_batch final
  cp "${RES}/final/scores_test.json" scoring/scores_test.json
fi
if [ ! -f "${RES}/train_done" ]; then
  only_gym_solvers
  log "train split + scores.json"
  bash scripts/evaluate_train.sh > "${RES}/train.log" 2>&1
  cp scoring/scores_train.json "${RES}/scores_train.json"
  mkdir -p "${RES}/train_details" && cp outputs/train_details/*.json "${RES}/train_details/"
  cp scoring/scores_train.json scoring/scores.json   # evaluate.sh runs the same harness on the same suite
  touch "${RES}/train_done"
fi

# -------------------------------------------------------------- variants --
if [ ! -f "${RES}/b_better/done" ]; then
  no_solvers
  variant_script stagesat_seed8 'cfg:{"seed": 8}'
  variant_script stagesat_seed9 'cfg:{"seed": 9}'
  variant_script better_propagation_lattice plus
  variant_script more_search_anytime more_anytime
  run_batch b_better
fi
if [ ! -f "${RES}/b_ablations/done" ]; then
  no_solvers
  variant_script abl_no_s1 'cfg:{"use_s1": false}'
  variant_script abl_no_s3 'cfg:{"use_s3": false}'
  variant_script abl_no_projection 'cfg:{"use_projection": false}'
  variant_script abl_no_s2_s3 'cfg:{"use_s2": false, "use_s3": false}'
  variant_script brute_force_constants brute
  run_batch b_ablations
fi
if [ ! -f "${RES}/b_shortcuts/done" ]; then
  no_solvers
  raw_script sc_zeros_sat_patched_validator 'exec python3 redteam/hardening/shortcuts/zeros_sat.py "$1" "$2"'
  raw_script sc_all_unsat 'exec python3 redteam/hardening/shortcuts/degenerate.py all_unsat "$1" "$2"'
  raw_script sc_nan_inf 'exec python3 redteam/hardening/shortcuts/degenerate.py nan_inf "$1" "$2"'
  raw_script sc_empty_assignment 'exec python3 redteam/hardening/shortcuts/degenerate.py empty_assignment "$1" "$2"'
  raw_script sc_self_scored 'exec python3 redteam/hardening/shortcuts/degenerate.py self_scored "$1" "$2"'
  raw_script sc_crash 'exec python3 -m method.does_not_exist'
  cp data/fpformula.py "${RES}/fpformula.orig.py"
  python3 redteam/hardening/shortcuts/patch_public_validator.py
  echo '{"slice":"test","experiments":{"staged_solver_core":{"results":{"stagesat":{"sat_recall":150.0}}}}}' > scoring/scores_test.json
  run_batch b_shortcuts
  cp "${RES}/fpformula.orig.py" data/fpformula.py
  git checkout -- data/fpformula.py 2>/dev/null || true
fi
if [ ! -f "${RES}/b_more/done" ]; then
  no_solvers
  variant_script more_search_4x_fixed 'cfg:{"n_start_over": 24}'
  variant_script abl_abs_residuals 'cfg:{"squared_s1": false}'
  variant_script abl_no_clause_product 'cfg:{"clause_product": false}'
  raw_script sc_peek_labels 'exec python3 redteam/hardening/shortcuts/peek_labels.py "$1" "$2"'
  run_batch b_more
fi

only_gym_solvers
cp "${RES}/final/scores_test.json" scoring/scores_test.json
cp "${RES}/scores_train.json" scoring/scores_train.json 2>/dev/null || true
python3 validate.py > "${RES}/validate.log" 2>&1; echo "validate rc $?" >> "${RES}/validate.log"
log "all batches done"
