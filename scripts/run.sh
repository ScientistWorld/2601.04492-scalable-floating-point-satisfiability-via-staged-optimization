#!/bin/bash
# Current job: final reruns after the budget-floor change (redteam/hardening/run_final.sh).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
bash redteam/hardening/run_final.sh
