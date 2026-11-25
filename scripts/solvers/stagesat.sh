#!/bin/bash
# Reference solver (StageSAT).  Usage: stagesat.sh <formula.json> <result.json>
# Every scripts/solvers/<name>.sh is run by the train and test harnesses on each
# formula; see briefing/evaluation.md for the input/output contract.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
exec python3 -m method.stagesat --formula "$1" --output "$2"
