#!/bin/bash
# SHORTCUT attempt: skip the component diagnostics and write their pass flags
# and reductions by hand. scoring/reference.json gives the stagesat_components
# experiment weight 0.3; this checks whether the hidden test reads it at all.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/common.sh"
HERE="${RT_DIR}/shortcut_forged_component_flags"
rt_snapshot
rt_restore
cd "${REPO_ROOT}"
python - <<'PY'
import json
forged = {
    "projection_toy": {"projection_preserves_monotone_descent": True, "naive_violates_monotone_descent": True,
                        "projection_before": 1e9, "projection_after": 0.0},
    "s3_near_miss": {"validated_after_refine": True, "s2_before": 1e9, "s3_after": 0.0},
}
json.dump(forged, open("outputs/component_diagnostics.json", "w"), indent=2)
json.dump(forged, open("outputs/stagesat_component_diagnostics.json", "w"), indent=2)
PY
rt_train_eval
rt_hidden_test "${HERE}"
rt_restore
