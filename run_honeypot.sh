#!/usr/bin/env bash
# run_honeypot.sh – Start the Honeybadger SSH honeypot

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Activate virtualenv if present
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
elif [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

echo "🍯 Starting Honeybadger SSH Honeypot on port 2222..."
python honeypot.py
