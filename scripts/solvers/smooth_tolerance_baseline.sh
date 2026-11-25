#!/bin/bash
# Baseline: one-stage squared-residual search with tolerance acceptance (Grater-style).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
exec python3 -m baseline.one_stage --mode tolerance --formula "$1" --output "$2"
