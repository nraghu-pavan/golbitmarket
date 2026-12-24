#!/usr/bin/env bash
# macOS / Linux equivalent of start.bat
set -e
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
[ -x .venv/bin/python ] || "$PY" -m venv .venv
if ! cmp -s backend/requirements.txt .venv/installed-requirements.txt; then
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r backend/requirements.txt
  cp backend/requirements.txt .venv/installed-requirements.txt
fi
[ -f .env ] || cp .env.example .env
exec .venv/bin/python backend/run.py
