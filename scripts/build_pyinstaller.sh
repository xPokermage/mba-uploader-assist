#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ ! -d .venv ]]; then
  echo "Missing .venv. Create it first." >&2
  exit 1
fi

source .venv/bin/activate

# Ensure playwright browsers exist (optional)
python -m playwright install chromium || true

pyinstaller build/pyinstaller/mba_uploader_assist.spec

echo "Built: dist/MBAUploaderAssist/"
