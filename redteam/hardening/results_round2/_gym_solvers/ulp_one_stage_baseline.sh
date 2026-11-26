#!/bin/bash
# Baseline: one-stage squared-ULP search with exact acceptance (XSat-style).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
exec python3 -m baseline.one_stage --mode ulp --formula "$1" --output "$2"
