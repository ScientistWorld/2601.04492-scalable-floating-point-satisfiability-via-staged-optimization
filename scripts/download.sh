#!/bin/bash
set -euo pipefail

# Estimated download size: 0 bytes. This scaled reproduction uses the
# tracked formula suite in data/benchmark_formulas.json and needs no external
# datasets or model weights.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"
mkdir -p data/downloads
echo "No external downloads required."
