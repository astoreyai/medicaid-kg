"""FastAPI application for the HHS Medical Knowledge Graph."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.config import CORS_ORIGINS, API_HOST, API_PORT, STATIC_DIR
from backend.graph.store import get_graph
from backend.data.connection import close_db
from backend.data import cache
from backend.api.graph_routes import router as graph_router
from backend.api.map_routes import router as map_router
from backend.api.drilldown_routes import router as drilldown_router
from backend.api.stats_routes import router as stats_router
from backend.api.agent_routes import router as agent_router
from backend.api.query_routes import router as query_router

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load graph on startup, cleanup on shutdown."""
    log.info("Starting HHS Knowledge Graph API...")
    get_graph()  # triggers load/build + precompute stats/search index
    cache.load_all()  # load pre-computed JSON into memory
    log.info("Graph + cache loaded, API ready.")
    yield
    log.info("Shutting down...")
    close_db()


app = FastAPI(
    title="HHS Medical Knowledge Graph",
    description="Interactive knowledge graph for Medicaid provider spending analysis",
    version="0.1.0",
    lifespan=lifespan,
)

# GZip responses > 500 bytes (big JSON payloads compress 5-10x)
app.add_middleware(GZipMiddleware, minimum_size=500)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Cache-Control for static-ish data
@app.middleware("http")
async def add_cache_headers(request: Request, call_next):
    response: Response = await call_next(request)
    path = request.url.path
    # Cached endpoints - data doesn't change between restarts
    if path.startswith("/api/map/states") or path.startswith("/api/map/categories"):
        response.headers["Cache-Control"] = "public, max-age=3600"
    elif path.startswith("/api/stats/") or path.startswith("/api/graph/metrics"):
        response.headers["Cache-Control"] = "public, max-age=3600"
    elif path.startswith("/api/map/timeline") or path.startswith("/api/map/arcs"):
        response.headers["Cache-Control"] = "public, max-age=1800"
    elif path.startswith("/api/drilldown/"):
        response.headers["Cache-Control"] = "public, max-age=1800"
    return response


# Register route modules
app.include_router(graph_router, prefix="/api/graph", tags=["graph"])
app.include_router(map_router, prefix="/api/map", tags=["map"])
app.include_router(drilldown_router, prefix="/api/drilldown", tags=["drilldown"])
app.include_router(stats_router, prefix="/api/stats", tags=["stats"])
app.include_router(agent_router, prefix="/api/agent", tags=["agent"])
app.include_router(query_router, prefix="/api/query", tags=["query"])


@app.get("/health")
async def health():
    return {"status": "ok"}


# Serve built frontend (production / Docker)
if STATIC_DIR.exists() and (STATIC_DIR / "index.html").exists():
    # Mount static assets (JS/CSS/images) - must come after API routes
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    # Serve index.html for all non-API, non-asset routes (SPA client-side routing)
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Try to serve the exact file first (e.g., us-states.json, favicon.ico)
        file_path = STATIC_DIR / full_path
        # Path traversal protection: ensure resolved path stays within STATIC_DIR
        if (
            full_path
            and file_path.resolve().is_relative_to(STATIC_DIR.resolve())
            and file_path.exists()
            and file_path.is_file()
        ):
            return FileResponse(file_path)
        # Fall back to index.html for SPA routing
        return FileResponse(STATIC_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host=API_HOST, port=API_PORT, reload=True)
