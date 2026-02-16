"""Stats routes: KPIs, trends, summary statistics - all cached at startup."""

from fastapi import APIRouter
from backend.graph.store import graph_kpis
from backend.data.taxonomies import STATE_TYPOLOGY

router = APIRouter()


@router.get("/kpis")
async def get_kpis():
    """Key performance indicators (pre-computed, O(1))."""
    return graph_kpis()


@router.get("/typology")
async def get_typology_summary():
    """P3 state typology summary."""
    type_counts: dict[str, int] = {}
    expansion_counts: dict[str, int] = {"Expansion": 0, "Non-Expansion": 0}

    for state, data in STATE_TYPOLOGY.items():
        mt = data["model_type"]
        type_counts[mt] = type_counts.get(mt, 0) + 1
        expansion_counts[data["expansion_status"]] = (
            expansion_counts.get(data["expansion_status"], 0) + 1
        )

    return {
        "typology_counts": type_counts,
        "expansion_counts": expansion_counts,
        "states": STATE_TYPOLOGY,
    }
