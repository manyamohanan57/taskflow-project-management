#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -x Backend/.venv/bin/python ]]; then
  python=Backend/.venv/bin/python
elif [[ -x Backend/.venv/Scripts/python.exe ]]; then
  python=Backend/.venv/Scripts/python.exe
else
  echo 'Backend virtual environment is missing.' >&2
  exit 1
fi
"$python" scripts/services.py stop
