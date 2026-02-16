"""Drill-down routes: serve from cache when available, fall back to 227M-row DuckDB."""

import re
import logging
from fastapi import APIRouter, Query, HTTPException
from backend.data.connection import get_db
from backend.data import cache
from backend.data.queries import (
    provider_detail,
    provider_timeline,
    hcpcs_detail,
    state_domain_breakdown,
    servicing_provider_detail,
    billing_flows_for_provider,
    hcpcs_tree,
    top_providers_by_type,
)
from backend.data.taxonomies import DOMAINS

log = logging.getLogger(__name__)
router = APIRouter()

VALID_PROVIDER_TYPES = {"Oncology", "Primary Care", "Behavioral Health", "Other"}


def _validate_npi(npi: str) -> None:
    if not re.match(r"^\d{10}$", npi):
        raise HTTPException(
            status_code=400, detail="Invalid NPI format: must be exactly 10 digits"
        )


def _validate_state(state: str) -> None:
    if not (len(state) == 2 and state.isalpha() and state.isupper()):
        raise HTTPException(
            status_code=400, detail="Invalid state code: must be 2 uppercase letters"
        )


def _validate_hcpcs(code: str) -> None:
    if not re.match(r"^[A-Z0-9]{1,5}$", code):
        raise HTTPException(
            status_code=400,
            detail="Invalid HCPCS code: must be 1-5 alphanumeric characters",
        )


def _validate_direction(direction: str) -> None:
    if direction not in ("outgoing", "incoming"):
        raise HTTPException(
            status_code=400,
            detail="Invalid direction: must be 'outgoing' or 'incoming'",
        )


def _validate_provider_type(provider_type: str) -> None:
    if provider_type not in VALID_PROVIDER_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid provider_type: must be one of {sorted(VALID_PROVIDER_TYPES)}",
        )


@router.get("/provider/{npi}")
async def get_provider_detail(npi: str):
    """Full billing provider spending detail."""
    _validate_npi(npi)

    cached = cache.get(f"provider_{npi}")
    if cached:
        return cached

    try:
        con = get_db()
        rows = con.execute(*provider_detail(npi)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_provider_detail")
        raise HTTPException(status_code=500, detail="Database error")

    cols = [
        "npi",
        "provider_name",
        "state",
        "city",
        "taxonomy",
        "provider_type",
        "entity_class",
        "hcpcs_code",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]
    return [dict(zip(cols, row)) for row in rows]


@router.get("/provider/{npi}/timeline")
async def get_provider_timeline(npi: str):
    """Monthly time series for a provider."""
    _validate_npi(npi)

    cached = cache.get(f"provider_tl_{npi}")
    if cached:
        return cached

    try:
        con = get_db()
        rows = con.execute(*provider_timeline(npi)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_provider_timeline")
        raise HTTPException(status_code=500, detail="Database error")

    cols = ["month", "total_paid", "total_claims", "total_beneficiaries"]
    return [dict(zip(cols, row)) for row in rows]


@router.get("/servicing/{npi}")
async def get_servicing_detail(npi: str):
    """Full servicing provider spending detail."""
    _validate_npi(npi)

    try:
        con = get_db()
        rows = con.execute(*servicing_provider_detail(npi)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_servicing_detail")
        raise HTTPException(status_code=500, detail="Database error")

    cols = [
        "npi",
        "provider_name",
        "state",
        "city",
        "taxonomy",
        "provider_type",
        "entity_class",
        "hcpcs_code",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]
    return [dict(zip(cols, row)) for row in rows]


@router.get("/provider/{npi}/billing-flows")
async def get_billing_flows(
    npi: str,
    direction: str = Query("outgoing", description="outgoing|incoming"),
):
    """NPI-level billing flows - who this provider bills for or who bills for them."""
    _validate_npi(npi)
    _validate_direction(direction)

    try:
        con = get_db()
        rows = con.execute(*billing_flows_for_provider(npi, direction)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_billing_flows")
        raise HTTPException(status_code=500, detail="Database error")

    cols = [
        "other_npi",
        "other_name",
        "other_state",
        "total_paid",
        "total_claims",
        "code_count",
    ]
    return [dict(zip(cols, row)) for row in rows]


@router.get("/hcpcs/{code}")
async def get_hcpcs_detail(code: str):
    """HCPCS code spending by state/year."""
    _validate_hcpcs(code)

    cached = cache.get(f"hcpcs_{code}")
    if cached:
        return cached

    try:
        con = get_db()
        rows = con.execute(*hcpcs_detail(code)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_hcpcs_detail")
        raise HTTPException(status_code=500, detail="Database error")

    cols = [
        "state",
        "year",
        "provider_count",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]
    return [dict(zip(cols, row)) for row in rows]


@router.get("/hcpcs-tree")
async def get_hcpcs_tree(
    prefix: str = Query("", description="HCPCS prefix to expand (empty=top level)"),
):
    """Hierarchical HCPCS code tree for browsing."""
    if prefix and not re.match(r"^[A-Z0-9]{1,5}$", prefix):
        raise HTTPException(
            status_code=400,
            detail="Invalid HCPCS prefix: must be 1-5 alphanumeric characters",
        )

    cached = cache.get(f"hcpcs_tree_{prefix or 'root'}")
    if cached:
        return cached

    try:
        con = get_db()
        rows = con.execute(*hcpcs_tree(prefix)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_hcpcs_tree")
        raise HTTPException(status_code=500, detail="Database error")

    cols = ["prefix", "code_count", "total_paid", "total_claims", "provider_count"]
    return [dict(zip(cols, row)) for row in rows]


@router.get("/top-providers")
async def get_top_providers(
    provider_type: str | None = Query(
        None, description="Oncology|Primary Care|Behavioral Health|Other"
    ),
    state: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
):
    """Top providers by spending, filterable by type and state."""
    if provider_type is not None:
        _validate_provider_type(provider_type)
    if state is not None:
        _validate_state(state)

    try:
        con = get_db()
        rows = con.execute(
            *top_providers_by_type(provider_type, state, limit)
        ).fetchall()
    except Exception:
        log.exception("DuckDB error in get_top_providers")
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


@router.get("/state/{abbrev}/domain/{domain_name}")
async def get_state_domain(abbrev: str, domain_name: str):
    """State x domain spending breakdown."""
    _validate_state(abbrev)

    codes = DOMAINS.get(domain_name)
    if not codes:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown domain: {domain_name}. Valid domains: {sorted(DOMAINS.keys())}",
        )

    cached = cache.get(f"state_domain_{abbrev}_{domain_name}")
    if cached:
        return cached

    try:
        con = get_db()
        rows = con.execute(*state_domain_breakdown(abbrev, codes)).fetchall()
    except Exception:
        log.exception("DuckDB error in get_state_domain")
        raise HTTPException(status_code=500, detail="Database error")

    cols = [
        "hcpcs_code",
        "year",
        "provider_count",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]
    return [dict(zip(cols, row)) for row in rows]
