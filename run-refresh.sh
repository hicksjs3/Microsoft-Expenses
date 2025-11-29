#!/bin/bash
# Run Full Data Refresh
# Handles paths with spaces correctly

cd "$(dirname "$0")" || exit 1
python3 scripts/run_full_refresh.py

