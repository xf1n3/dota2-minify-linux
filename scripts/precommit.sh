#!/usr/bin/env bash
# Local checks before committing: unit tests + build sanity.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
PY="${PYTHON:-.venv/bin/python}"
if [[ ! -x "$PY" ]]; then
  PY=python3
fi
echo "==> python unit tests"
"$PY" -m pytest -q
if [[ -d e2e/node_modules && -x /usr/bin/chromium ]]; then
  echo "==> playwright end-to-end tests"
  (cd e2e && npx playwright test)
else
  echo "==> skipping e2e (install e2e deps with: cd e2e && npm install)"
fi
echo "==> done"
