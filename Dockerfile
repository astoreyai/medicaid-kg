# =============================================================================
# Stage 1: Build frontend
# =============================================================================
FROM node:22-slim AS frontend-build

WORKDIR /build

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ .
RUN npm run build

# =============================================================================
# Stage 2: Python backend + built frontend
# =============================================================================
FROM python:3.12-slim

WORKDIR /app

# System dependencies for duckdb / numpy / hdbscan
# + Node.js for Claude Agent SDK (requires Claude Code CLI)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        libgomp1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 22 (required by Claude Agent SDK / Claude Code CLI)
COPY --from=frontend-build /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend-build /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# Install Claude Code CLI (required by claude-agent-sdk Python package)
RUN npm install -g @anthropic-ai/claude-code

# Python dependencies
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY backend/ /app/backend/

# Copy built frontend from stage 1
COPY --from=frontend-build /build/dist /app/static

# Copy scripts (for optional graph rebuild / cache warm inside container)
COPY scripts/ /app/scripts/

# Create data directory (graph.pkl and cache/ will live here via volume)
RUN mkdir -p /app/data

# The main.py expects to import as `backend.main`, so /app must be on PYTHONPATH
ENV PYTHONPATH=/app

# Runtime configuration (overridable)
ENV KG_HOST=0.0.0.0
ENV KG_PORT=8000
ENV KG_CORS_ORIGINS=http://localhost:8000
ENV DUCKDB_THREADS=4
ENV DUCKDB_MEMORY_LIMIT=4GB

EXPOSE 8000

# Healthcheck against the /health endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
