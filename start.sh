#!/bin/sh
# Starts Fire Atlas on macOS or Linux: sh start.sh
set -e
cd "$(dirname "$0")"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "Fire Atlas needs Python 3.10 or newer: https://www.python.org/downloads/"
  exit 1
fi
[ -x .venv/bin/python ] || python3 -m venv .venv
if ! cmp -s backend/requirements.txt .venv/installed.txt; then
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r backend/requirements.txt
  cp backend/requirements.txt .venv/installed.txt
fi
cd backend
exec ../.venv/bin/python -m fireatlas.cli serve --set-up "$@"
