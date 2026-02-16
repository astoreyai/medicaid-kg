#!/usr/bin/env bash
# Medicaid Knowledge Graph — Start
# Launches backend (port 8000) + frontend dev server (port 5173).
# Run stop.sh or double-click the Stop desktop launcher to shut down.

set -euo pipefail

KG_DIR="$(cd "$(dirname "$0")" && pwd)"
PID_FILE="$KG_DIR/.kg.pids"

if [ -f "$PID_FILE" ]; then
    echo "Already running (PID file exists). Run stop.sh first."
    # Try to open the browser anyway
    xdg-open http://localhost:5173 2>/dev/null &
    sleep 2
    exit 0
fi

cd "$KG_DIR"

echo "=== Medicaid Knowledge Graph ==="
echo ""

# Start backend
echo "[1/2] Starting backend on :8000 ..."
PYTHONPATH="$KG_DIR" uvicorn backend.main:app \
    --host 0.0.0.0 --port 8000 \
    > "$KG_DIR/.backend.log" 2>&1 &
BACKEND_PID=$!
echo "      Backend PID: $BACKEND_PID"

# Start frontend dev server
echo "[2/2] Starting frontend on :5173 ..."
cd "$KG_DIR/frontend"
npx vite --port 5173 \
    > "$KG_DIR/.frontend.log" 2>&1 &
FRONTEND_PID=$!
echo "      Frontend PID: $FRONTEND_PID"
cd "$KG_DIR"

# Save PIDs
echo "$BACKEND_PID" > "$PID_FILE"
echo "$FRONTEND_PID" >> "$PID_FILE"

# Wait for backend health
echo ""
echo "Waiting for backend to start ..."
for i in $(seq 1 30); do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "Backend ready."
        break
    fi
    sleep 2
done

# Open browser
echo "Opening http://localhost:5173 ..."
xdg-open http://localhost:5173 2>/dev/null &

echo ""
echo "Running. Logs:"
echo "  Backend:  $KG_DIR/.backend.log"
echo "  Frontend: $KG_DIR/.frontend.log"
echo ""
echo "To stop: ./stop.sh or double-click the Stop launcher."
