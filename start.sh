#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -f Backend/.env ]]; then
  echo 'Copy Backend/.env.example to Backend/.env and configure PostgreSQL, JWT and the admin account.' >&2
  exit 1
fi
if [[ ! -f Frontend/package.json || ! -d Frontend/node_modules ]]; then
  echo 'Run npm ci in Frontend before starting.' >&2
  exit 1
fi
if [[ -x Backend/.venv/bin/python ]]; then
  python=Backend/.venv/bin/python
elif [[ -x Backend/.venv/Scripts/python.exe ]]; then
  python=Backend/.venv/Scripts/python.exe
else
  echo 'Create Backend/.venv and install Backend/requirements.txt first.' >&2
  exit 1
fi
"$python" scripts/services.py start
