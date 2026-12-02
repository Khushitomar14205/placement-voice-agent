#!/bin/bash
# Run the Placement Drive Assistant locally.
# Usage: bash run.sh
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python scripts/seed_db.py
echo "Starting server on http://localhost:8000"
echo "Simulator: http://localhost:8000/simulator"
.venv/bin/uvicorn app.twilio_app:app --host 0.0.0.0 --port 8000
