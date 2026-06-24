#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$ROOT/services/lifecycle-api"

cd "$API_DIR"
export PYTHONPATH="$ROOT:$ROOT/integrations/..:$API_DIR"

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
