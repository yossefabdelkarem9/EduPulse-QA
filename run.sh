#!/usr/bin/env bash
# One-command start (Linux / macOS): creates the environment on first run, then starts the app.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
.venv/bin/streamlit run app.py

