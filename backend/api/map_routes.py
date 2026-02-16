"""Map API routes: choropleth, provider scatter, arcs, hexbin, timeline."""

import re
import logging
from fastapi import APIRouter, Query, HTTPException
from backend.data.connection import get_db
from backend.data import cache
from backend.data.queries import (
    state_spending_summary,
    provider_scatter,
    billing_arcs,
    timeline_series,
)
from backend.data.taxonomies import DRUG_CLASS, STATE_TYPOLOGY, SPENDING_CATEGORIES

log = logging.getLogger(__name__)
router = APIRouter()

VALID_METRICS = {"spending", "j9", "survivorship", "providers"}
VALID_DRUG_CLASSES = set(DRUG_CLASS.keys())
VALID_TIMELINE_METRICS = {"spending", "claims", "beneficiaries", "providers"}


def _validate_state(state: str) -> None:
    if not (len(state) == 2 and state.isalpha() and state.isupper()):
        raise HTTPException(
            status_code=400, detail="Invalid state code: must be 2 uppercase letters"
        )


def _validate_year(year: str) -> None:
    if not re.match(r"^\d{4}$", year):
        raise HTTPException(
            status_code=400, detail="Invalid year format: must be 4 digits"
        )


@router.get("/states")
async def get_states(
    metric: str = Query("spending", description="spending|j9|survivorship|providers"),
):
    """State GeoJSON with properties for Deck.gl GeoJsonLayer."""
    if metric not in VALID_METRICS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid metric: {metric}. Must be one of {sorted(VALID_METRICS)}",
        )

    cached = cache.get("states")
    if cached:
        return cached

    try:
        con = get_db()
        rows = con.execute(*state_spending_summary()).fetchall()
    except Exception:
        log.exception("DuckDB error in get_states")
        raise HTTPException(status_code=500, detail="Database error")

    # Build column list dynamically: base cols + category spending cols
    base_cols = [
        "state",
        "provider_count",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]
    cat_cols = [
        f"{cat_id}_spending"
        for cat_id, cat in SPENDING_CATEGORIES.items()
        if cat.get("sql")
    ]
    cols = base_cols + cat_cols

    state_data = {}
    for row in rows:
        data = dict(zip(cols, row))
        st = data["state"]
        if st:
            typology = STATE_TYPOLOGY.get(st, {})
            # Convert all numeric values to float
            entry = {"state": st}
            for k, v in data.items():
                if k == "state":
                    continue
                entry[k] = float(v) if v is not None else 0.0
            entry["model_type"] = typology.get("model_type", "Unknown")
            entry["expansion_status"] = typology.get("expansion_status", "Unknown")
            entry["composite_score"] = typology.get("composite_score", 0.0)
            state_data[st] = entry

    return {"states": state_data, "metric": metric}


@router.get("/categories")
async def get_categories():
    """Return all available spending metric categories."""
    try:
        groups: dict[str, list] = {}
        for cat_id, cat in SPENDING_CATEGORIES.items():
            group = cat["group"]
            if group not in groups:
                groups[group] = []
            groups[group].append(
                {
                    "id": cat_id,
                    "label": cat["label"],
                    "field": f"{cat_id}_spending" if cat.get("sql") else cat_id,
                }
            )
        return {"groups": groups}
    except Exception:
        log.exception("Error in get_categories")
        raise HTTPException(status_code=500, detail="Error building categories")


@router.get("/providers")
async def get_providers(
    state: str | None = Query(None),
    year: str | None = Query(None),
    limit: int = Query(5000, ge=1, le=50000),
):
    """Provider scatter data for ScatterplotLayer."""
    if state is not None:
        _validate_state(state)
    if year is not None:
        _validate_year(year)

    if state and not year:
        cached = cache.get(f"providers_{state}")
        if cached:
            return cached[:limit]

    try:
        con = get_db()
        sql, params = provider_scatter(state=state, year=year)
        sql += f" LIMIT {min(limit, 50000)}"
        rows = con.execute(sql, params).fetchall()
    except Exception:
        log.exception("DuckDB error in get_providers")
        raise HTTPException(status_code=500, detail="Database error")

    cols = [
        "npi",
        "provider_name",
        "state",
        "city",
        "taxonomy",
        "provider_type",
        "entity_class",
        "total_paid",
        "total_claims",
    ]

    return [dict(zip(cols, row)) for row in rows]


@router.get("/arcs")
async def get_arcs(
    state: str | None = Query(None),
    drug_class: str | None = Query(
        None, description="immunotherapy|targeted|chemotherapy|hormonal"
    ),
):
    """Billing flow arcs for ArcLayer."""
    if state is not None:
        _validate_state(state)
    if drug_class is not None and drug_class not in VALID_DRUG_CLASSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid drug_class: {drug_class}. Must be one of {sorted(VALID_DRUG_CLASSES)}",
        )

    if not state and drug_class:
        cached = cache.get(f"arcs_{drug_class}")
        if cached:
            return cached
    if not state and not drug_class:
        cached = cache.get("arcs_national")
        if cached:
            return cached

    codes = DRUG_CLASS.get(drug_class) if drug_class else None

    try:
        con = get_db()
        rows = con.execute(
            *billing_arcs(state=state, drug_class_codes=codes)
        ).fetchall()
    except Exception:
        log.exception("DuckDB error in get_arcs")
        raise HTTPException(status_code=500, detail="Database error")

    cols = ["billing_state", "servicing_state", "total_paid", "total_claims"]

    return [dict(zip(cols, row)) for row in rows]


@router.get("/hexbin")
async def get_hexbin(
    domain: str | None = Query(None),
):
    """Provider locations for HexagonLayer aggregation."""
    from backend.config import PROVIDER_GEO_CSV
    import csv

    if not PROVIDER_GEO_CSV.exists():
        raise HTTPException(
            status_code=404,
            detail="Geocoded provider data not available. Run geocode_providers.py first.",
        )

    try:
        providers = []
        with open(PROVIDER_GEO_CSV) as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("lat") and row.get("lon"):
                    providers.append(
                        {
                            "npi": row["npi"],
                            "lat": float(row["lat"]),
                            "lon": float(row["lon"]),
                            "spending": float(row.get("total_paid", 0)),
                            "provider_type": row.get("provider_type", "Other"),
                        }
                    )
    except HTTPException:
        raise
    except Exception:
        log.exception("Error reading geocoded provider data")
        raise HTTPException(status_code=500, detail="Error reading provider data")

    return {"providers": providers}


@router.get("/timeline")
async def get_timeline(
    state: str | None = Query(None),
    metric: str = Query("spending"),
):
    """Monthly time series for time slider animation."""
    if state is not None:
        _validate_state(state)
    if metric not in VALID_TIMELINE_METRICS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid metric: {metric}. Must be one of {sorted(VALID_TIMELINE_METRICS)}",
        )

    key = f"timeline_{state}" if state else "timeline_national"
    cached = cache.get(key)
    if cached:
        return cached

    try:
        con = get_db()
        rows = con.execute(*timeline_series(state=state)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_timeline")
        raise HTTPException(status_code=500, detail="Database error")

    cols = [
        "month",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
        "provider_count",
    ]

    return [dict(zip(cols, row)) for row in rows]
