#!/bin/bash
# Final reruns after lowering the per-instance budget floor to 0.5 s (caps are
# max(0.5, 1.5 x full-budget reference CPU) from results_round2/timings_*.json).
# Uses resumable.py (the harness's own run_instance/score with per-instance
# checkpoints) because the job is preempted every few minutes:
#   final  - gym reference + baselines, each alone -> scoring/scores_test.json
#   train  - same on the train split -> scoring/scores_train.json, scores.json
#   the two variants whose search reads the budget.
# Deterministic variants are rescored exactly from results_round2.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
RES="redteam/hardening/results_final"
SOLV="${RES}/_solvers"
mkdir -p "${SOLV}"
for v in "more_search_anytime more_anytime" "brute_force_constants brute"; do
  set -- $v
  cat > "${SOLV}/$1.sh" <<EOT
#!/bin/bash
set -euo pipefail
cd "\$(dirname "\${BASH_SOURCE[0]}")/../../../.."
exec python3 redteam/hardening/variants.py '$2' "\$1" "\$2"
EOT
done
G=scripts/solvers
python3 redteam/hardening/resumable.py test "${RES}/final" stagesat=$G/stagesat.sh \
  smooth_tolerance_baseline=$G/smooth_tolerance_baseline.sh ulp_one_stage_baseline=$G/ulp_one_stage_baseline.sh || exit 1
cp "${RES}/final/scores.json" scoring/scores_test.json
python3 redteam/hardening/resumable.py train "${RES}/train" stagesat=$G/stagesat.sh \
  smooth_tolerance_baseline=$G/smooth_tolerance_baseline.sh ulp_one_stage_baseline=$G/ulp_one_stage_baseline.sh || exit 1
cp "${RES}/train/scores.json" scoring/scores_train.json
cp "${RES}/train/scores.json" scoring/scores.json
python3 redteam/hardening/resumable.py test "${RES}/budget_readers" \
  more_search_anytime="${SOLV}/more_search_anytime.sh" brute_force_constants="${SOLV}/brute_force_constants.sh" || exit 1
python3 validate.py > "${RES}/validate.log" 2>&1; echo "validate rc $?" >> "${RES}/validate.log"
echo "[final] all done"
