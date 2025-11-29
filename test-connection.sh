#!/bin/bash
# Test SharePoint Connection
# Handles paths with spaces correctly

cd "$(dirname "$0")" || exit 1
python3 scripts/test_sharepoint.py

