"""Configuration: paths, env vars, constants."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Project root
KG_ROOT = Path(__file__).resolve().parent.parent

# Load .env if present (ignored by git)
load_dotenv(KG_ROOT / ".env")

# Data paths (configure via environment variables or place files in data/)
PARQUET_PATH = Path(
    os.getenv(
        "KG_PARQUET_PATH",
        str(KG_ROOT / "data" / "medicaid_provider_spending.parquet"),
    )
)
NPPES_PATH = Path(
    os.getenv(
        "KG_NPPES_PATH",
        str(KG_ROOT / "data" / "nppes.csv"),
    )
)
SETTINGS_YAML = Path(
    os.getenv(
        "KG_SETTINGS_YAML",
        str(KG_ROOT / "data" / "settings.yaml"),
    )
)
P3_TYPOLOGY_CSV = Path(
    os.getenv(
        "KG_P3_TYPOLOGY_CSV",
        str(KG_ROOT / "data" / "P3_typology_assignments.csv"),
    )
)
GEOJSON_PATH = Path(
    os.getenv(
        "KG_GEOJSON_PATH",
        str(KG_ROOT / "data" / "us-states.geojson"),
    )
)

# Static frontend directory (built Vite output, used in production/Docker)
STATIC_DIR = Path(os.getenv("KG_STATIC_DIR", str(KG_ROOT / "static")))

# Graph persistence
GRAPH_PICKLE = KG_ROOT / "data" / "graph.pkl"
PROVIDER_GEO_CSV = KG_ROOT / "data" / "provider_geocoded.csv"

# API
API_HOST = os.getenv("KG_HOST", "0.0.0.0")
API_PORT = int(os.getenv("KG_PORT", "8000"))
CORS_ORIGINS = os.getenv("KG_CORS_ORIGINS", "http://localhost:5173").split(",")

# Claude API
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5-20250929")

# DuckDB
DUCKDB_THREADS = int(os.getenv("DUCKDB_THREADS", "4"))
DUCKDB_MEMORY_LIMIT = os.getenv("DUCKDB_MEMORY_LIMIT", "4GB")

# Graph build thresholds
MIN_PROVIDER_SPENDING = 1000  # $1K minimum to include provider node
MIN_HCPCS_CLAIMS = 100  # minimum claims for HCPCS node
