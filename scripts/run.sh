#!/bin/bash
# Current job: hardening calibration + audit (see redteam/hardening/run_audit.sh).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
bash redteam/hardening/run_audit.sh
