#!/bin/bash
# Startup script for Microsoft Cost Analytics System

cd "$(dirname "$0")"

echo "Microsoft Cost Analytics System"
echo "================================"
echo ""
echo "Choose interface:"
echo "  1. Web Interface (New Window) - Recommended"
echo "  2. Command Line Menu"
echo ""
read -p "Select option (1 or 2): " choice

if [ "$choice" = "1" ]; then
    python3 scripts/launch_web.py
elif [ "$choice" = "2" ]; then
    echo ""
    python3 scripts/cli_menu.py
else
    echo "Invalid option. Exiting."
    exit 1
fi

