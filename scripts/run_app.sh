#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Activate venv
if [[ -f ".venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source ".venv/bin/activate"
else
  echo "ERROR: .venv not found. Create it first." >&2
  exit 1
fi

export PYTHONPATH="${PYTHONPATH:-}:src"

LOG_DIR="$HOME/.local/share/mba_uploader_assist/logs"
mkdir -p "$LOG_DIR"

echo "Starting MBA Uploader Assist…"
echo "Logs: $LOG_DIR"

echo "Tip: Press Ctrl+C to stop the restart loop."

while true; do
  ts=$(date -Iseconds)
  echo "[$ts] launch" | tee -a "$LOG_DIR/run_app.log"

  python -m app.main 2>&1 | tee -a "$LOG_DIR/run_app.log"

  code=${PIPESTATUS[0]}
  ts=$(date -Iseconds)
  echo "[$ts] exited code=$code" | tee -a "$LOG_DIR/run_app.log"

  # If user closed the app normally, still restart unless STOP_ON_EXIT=1
  if [[ "${STOP_ON_EXIT:-0}" == "1" ]]; then
    echo "STOP_ON_EXIT=1 set; stopping." | tee -a "$LOG_DIR/run_app.log"
    exit $code
  fi

  echo "Restarting in 2s…" | tee -a "$LOG_DIR/run_app.log"
  sleep 2

done
