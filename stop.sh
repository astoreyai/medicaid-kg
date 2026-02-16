#!/usr/bin/env bash
# Medicaid Knowledge Graph — Stop
# Kills the backend + frontend processes started by start.sh.

set -euo pipefail

KG_DIR="$(cd "$(dirname "$0")" && pwd)"
PID_FILE="$KG_DIR/.kg.pids"

if [ ! -f "$PID_FILE" ]; then
    echo "Not running (no PID file)."
    # Kill any stragglers on the ports anyway
    fuser -k 8000/tcp 2>/dev/null && echo "Killed process on :8000"
    fuser -k 5173/tcp 2>/dev/null && echo "Killed process on :5173"
    exit 0
fi

echo "=== Stopping Medicaid Knowledge Graph ==="

while IFS= read -r pid; do
    if kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null && echo "Stopped PID $pid"
    else
        echo "PID $pid already stopped"
    fi
done < "$PID_FILE"

rm -f "$PID_FILE"

# Clean up any orphans on the ports
sleep 1
fuser -k 8000/tcp 2>/dev/null || true
fuser -k 5173/tcp 2>/dev/null || true

echo "Done."
