# Development Guide

## Local Setup

### Backend

```bash
# Python 3.11+ required
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# For agent features: install Claude Code CLI
npm install -g @anthropic-ai/claude-code

# Configure environment
cp .env.example .env
# Edit .env with actual data file paths + ANTHROPIC_API_KEY

# Build graph (one-time, ~5 min)
python -m scripts.build_graph

# Warm cache (optional, ~10 min)
python -m scripts.warm_cache

# Run backend with hot reload
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

```bash
cd frontend
npm ci
npm run dev        # Dev server on http://localhost:5173
npm run build      # Production build to dist/
npx tsc --noEmit   # Type check
```

## Linting

```bash
# Python (ruff)
ruff check backend/
ruff check --fix backend/   # Auto-fix

# TypeScript
cd frontend && npx tsc --noEmit
```

## Adding a New API Endpoint

1. Add the query function to `backend/data/queries.py` (return `(sql, params)` tuple)
2. Add the route to the appropriate `backend/api/*_routes.py`
3. Add input validation (NPI, state, HCPCS patterns)
4. Use parameterized queries -- never interpolate user input into SQL
5. Return generic error messages in 500 handlers (log details server-side)

## Adding a New Graph Node Type

1. Add the entity type to `backend/graph/models.py`
2. Add node construction in `backend/graph/builder.py`
3. Add serialization in `backend/graph/serializers.py`
4. Create a custom React Flow node in `frontend/src/components/graph/nodes/`
5. Register it in `GraphCanvas.tsx` nodeTypes

## Adding a New Map Layer

1. Add the API endpoint in `backend/api/map_routes.py`
2. Add the Deck.gl layer in `frontend/src/components/map/MapView.tsx`
3. Add toggle in `frontend/src/components/map/MapControls.tsx`
4. Add state to `frontend/src/stores/mapStore.ts`

## Adding a New Agent Tool

1. Define the tool in `backend/agents/tools.py` using the `@tool` decorator:
   ```python
   @tool("tool_name", "Description of what it does", {"param": str})
   async def my_tool(args: dict[str, Any]) -> dict[str, Any]:
       return {"content": [{"type": "text", "text": "result"}]}
   ```
2. Add it to the tools list in `create_medicaid_mcp_server()`
3. Add the tool name to `allowed_tools` in `backend/agents/nl_agent.py`:
   ```python
   allowed_tools=["mcp__medicaid__tool_name", ...]
   ```

## Key Architecture Decisions

- **No Neo4j** -- Graph is small enough for in-memory NetworkX. Zero infrastructure.
- **DuckDB over Postgres** -- In-process, zero setup. Reads parquet directly.
- **Pickle + HMAC** -- Fast graph persistence with integrity verification.
- **Pre-computed cache** -- JSON files eliminate runtime parquet scans for common queries.
- **Agent SDK over raw API** -- Claude Agent SDK handles tool loop, streaming, retries.
- **Zustand over Redux** -- Minimal boilerplate for cross-component state.
- **Deck.gl over Leaflet** -- WebGL rendering for 35K+ provider pins.
