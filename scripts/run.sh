#!/bin/bash
set -euo pipefail

cd /home/user
./scripts/evaluate_train.sh
./scripts/evaluate_test.sh
