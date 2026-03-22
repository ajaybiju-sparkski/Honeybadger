#!/usr/bin/env bash
# run_dashboard.sh – Start the Honeybadger Streamlit dashboard

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Activate virtualenv if present
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
elif [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

echo "🍯 Starting Honeybadger dashboard at http://localhost:8501 ..."
streamlit run dashboard.py
