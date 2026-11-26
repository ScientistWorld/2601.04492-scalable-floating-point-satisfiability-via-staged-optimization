#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
exec python3 redteam/hardening/variants.py 'cfg:{"use_s2": false, "use_s3": false}' "$1" "$2"
