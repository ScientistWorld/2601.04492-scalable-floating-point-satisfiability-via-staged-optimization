#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
exec python3 redteam/hardening/variants.py 'cfg:{"seed": 9}' "$1" "$2"
