"""Ad-hoc query builder routes - flexible aggregation against 227M-row parquet."""

import re
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from backend.data.connection import get_db
from backend.data.taxonomies import PROVIDER_TYPE_CASE, SPENDING_CATEGORIES

log = logging.getLogger(__name__)
router = APIRouter()

VALID_GROUP_BY = {
    "billing_state",
    "servicing_state",
    "hcpcs_code",
    "year",
    "month",
    "provider_type",
    "billing_npi",
    "servicing_npi",
    "entity_class",
}
VALID_SORT_BY = {"total_paid", "total_claims", "total_beneficiaries", "provider_count"}
VALID_PROVIDER_TYPES = {"Oncology", "Primary Care", "Behavioral Health", "Other"}
VALID_ENTITY_CLASSES = {"Individual", "Organization"}


class QueryRequest(BaseModel):
    """Flexible query builder parameters."""

    # Dimension filters
    billing_state: list[str] | None = None
    servicing_state: list[str] | None = None
    provider_type: list[str] | None = None  # Oncology, Primary Care, etc.
    entity_class: list[str] | None = None  # Individual, Organization
    hcpcs_prefix: str | None = None  # e.g. "J9", "992", "T10"
    hcpcs_codes: list[str] | None = None  # exact codes
    year_min: str | None = None  # "2018"
    year_max: str | None = None  # "2024"
    spending_min: float | None = None
    spending_max: float | None = None
    npi: str | None = None  # specific provider

    # Aggregation
    group_by: list[str] = [
        "billing_state"
    ]  # billing_state, servicing_state, hcpcs_code, year, provider_type, billing_npi
    sort_by: str = "total_paid"
    sort_desc: bool = True
    limit: int = 100

    @field_validator("billing_state", "servicing_state")
    @classmethod
    def validate_states(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        for state in v:
            if not (len(state) == 2 and state.isalpha() and state.isupper()):
                raise ValueError(
                    f"Invalid state code: {state}. Must be 2 uppercase letters."
                )
        return v

    @field_validator("provider_type")
    @classmethod
    def validate_provider_types(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        for pt in v:
            if pt not in VALID_PROVIDER_TYPES:
                raise ValueError(
                    f"Invalid provider_type: {pt}. Must be one of {sorted(VALID_PROVIDER_TYPES)}"
                )
        return v

    @field_validator("entity_class")
    @classmethod
    def validate_entity_classes(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        for ec in v:
            if ec not in VALID_ENTITY_CLASSES:
                raise ValueError(
                    f"Invalid entity_class: {ec}. Must be one of {sorted(VALID_ENTITY_CLASSES)}"
                )
        return v

    @field_validator("hcpcs_prefix")
    @classmethod
    def validate_hcpcs_prefix(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.match(r"^[A-Z0-9]{1,5}$", v):
            raise ValueError(
                "Invalid hcpcs_prefix: must be 1-5 alphanumeric characters"
            )
        return v

    @field_validator("hcpcs_codes")
    @classmethod
    def validate_hcpcs_codes(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        for code in v:
            if not re.match(r"^[A-Z0-9]{1,5}$", code):
                raise ValueError(
                    f"Invalid HCPCS code: {code}. Must be 1-5 alphanumeric characters."
                )
        return v

    @field_validator("year_min", "year_max")
    @classmethod
    def validate_year(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.match(r"^\d{4}$", v):
            raise ValueError(f"Invalid year: {v}. Must be 4 digits.")
        return v

    @field_validator("npi")
    @classmethod
    def validate_npi(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.match(r"^\d{10}$", v):
            raise ValueError("Invalid NPI: must be exactly 10 digits")
        return v

    @field_validator("group_by")
    @classmethod
    def validate_group_by(cls, v: list[str]) -> list[str]:
        for gb in v:
            if gb not in VALID_GROUP_BY:
                raise ValueError(
                    f"Invalid group_by value: {gb}. Must be one of {sorted(VALID_GROUP_BY)}"
                )
        return v

    @field_validator("sort_by")
    @classmethod
    def validate_sort_by(cls, v: str) -> str:
        if v not in VALID_SORT_BY:
            raise ValueError(
                f"Invalid sort_by: {v}. Must be one of {sorted(VALID_SORT_BY)}"
            )
        return v

    @field_validator("limit")
    @classmethod
    def validate_limit(cls, v: int) -> int:
        if v < 1 or v > 500:
            raise ValueError("Limit must be between 1 and 500")
        return v


@router.post("/execute")
async def execute_query(req: QueryRequest):
    """Build and execute an aggregation query from filter parameters."""
    select_cols = []
    group_cols = []
    where_parts = []
    joins = set()

    # Map group_by to SQL columns
    col_map = {
        "billing_state": ("bn.state", "billing_state"),
        "servicing_state": ("sn.state", "servicing_state"),
        "hcpcs_code": ("p.HCPCS_CODE", "hcpcs_code"),
        "year": ("SUBSTRING(p.CLAIM_FROM_MONTH, 1, 4)", "year"),
        "month": ("p.CLAIM_FROM_MONTH", "month"),
        "provider_type": (f"{PROVIDER_TYPE_CASE}", "provider_type"),
        "billing_npi": ("p.BILLING_PROVIDER_NPI_NUM", "billing_npi"),
        "servicing_npi": ("p.SERVICING_PROVIDER_NPI_NUM", "servicing_npi"),
        "entity_class": (
            "CASE WHEN bn.entity_type = '1' THEN 'Individual' WHEN bn.entity_type = '2' THEN 'Organization' ELSE 'Unknown' END",
            "entity_class",
        ),
    }

    for gb in req.group_by:
        if gb in col_map:
            expr, alias = col_map[gb]
            select_cols.append(f"{expr} AS {alias}")
            group_cols.append(alias)
            # Track required joins
            if "bn." in expr:
                joins.add("billing")
            if "sn." in expr:
                joins.add("servicing")
            if "taxonomy" in expr.lower() or "provider_type" in expr.lower():
                joins.add("billing")

    # Always include aggregates
    agg_cols = [
        "COUNT(DISTINCT p.BILLING_PROVIDER_NPI_NUM) AS provider_count",
        "SUM(p.TOTAL_PAID) AS total_paid",
        "SUM(p.TOTAL_CLAIMS) AS total_claims",
        "SUM(p.TOTAL_UNIQUE_BENEFICIARIES) AS total_beneficiaries",
    ]

    # Build WHERE clauses with parameterized queries
    params: list = []

    def next_param(value) -> str:
        """Add a value to params and return its positional placeholder."""
        params.append(value)
        return f"${len(params)}"

    if req.billing_state:
        joins.add("billing")
        placeholders = ", ".join(next_param(s) for s in req.billing_state)
        where_parts.append(f"bn.state IN ({placeholders})")

    if req.servicing_state:
        joins.add("servicing")
        placeholders = ", ".join(next_param(s) for s in req.servicing_state)
        where_parts.append(f"sn.state IN ({placeholders})")

    if req.provider_type:
        joins.add("billing")
        # Sub-select approach: filter after grouping
        pass  # handled in HAVING/outer filter below

    if req.hcpcs_prefix:
        p_ref = next_param(req.hcpcs_prefix + "%")
        where_parts.append(f"p.HCPCS_CODE LIKE {p_ref}")

    if req.hcpcs_codes:
        placeholders = ", ".join(next_param(c) for c in req.hcpcs_codes)
        where_parts.append(f"p.HCPCS_CODE IN ({placeholders})")

    if req.year_min:
        p_ref = next_param(req.year_min)
        where_parts.append(f"SUBSTRING(p.CLAIM_FROM_MONTH, 1, 4) >= {p_ref}")

    if req.year_max:
        p_ref = next_param(req.year_max)
        where_parts.append(f"SUBSTRING(p.CLAIM_FROM_MONTH, 1, 4) <= {p_ref}")

    if req.npi:
        p_billing = next_param(req.npi)
        p_servicing = next_param(req.npi)
        where_parts.append(
            f"(p.BILLING_PROVIDER_NPI_NUM = {p_billing} OR p.SERVICING_PROVIDER_NPI_NUM = {p_servicing})"
        )

    if req.spending_min is not None:
        p_ref = next_param(req.spending_min)
        where_parts.append(f"p.TOTAL_PAID >= {p_ref}")

    if req.spending_max is not None:
        p_ref = next_param(req.spending_max)
        where_parts.append(f"p.TOTAL_PAID <= {p_ref}")

    # Build JOIN clauses
    join_sql = ""
    if "billing" in joins:
        join_sql += "\n    LEFT JOIN nppes bn ON p.BILLING_PROVIDER_NPI_NUM = bn.npi"
    if "servicing" in joins:
        join_sql += "\n    LEFT JOIN nppes sn ON p.SERVICING_PROVIDER_NPI_NUM = sn.npi"

    where_sql = ("\n    WHERE " + " AND ".join(where_parts)) if where_parts else ""
    group_sql = (
        ("\n    GROUP BY " + ", ".join(str(i + 1) for i in range(len(group_cols))))
        if group_cols
        else ""
    )

    # Sort
    sort_col = req.sort_by if req.sort_by in VALID_SORT_BY else "total_paid"
    sort_dir = "DESC" if req.sort_desc else "ASC"

    all_select = (
        ", ".join(select_cols + agg_cols) if select_cols else ", ".join(agg_cols)
    )

    limit_ref = next_param(min(req.limit, 500))

    sql = f"""
    SELECT {all_select}
    FROM medicaid p{join_sql}{where_sql}{group_sql}
    ORDER BY {sort_col} {sort_dir}
    LIMIT {limit_ref}
    """

    # Provider type filter: wrap in subquery if needed
    if req.provider_type:
        placeholders = ", ".join(next_param(t) for t in req.provider_type)
        sql = f"""
        SELECT * FROM ({sql}) sub
        WHERE provider_type IN ({placeholders})
        """

    # Entity class filter: wrap in subquery if needed
    if req.entity_class:
        placeholders = ", ".join(next_param(c) for c in req.entity_class)
        sql = f"""
        SELECT * FROM ({sql}) sub2
        WHERE entity_class IN ({placeholders})
        """

    con = get_db()
    try:
        result = con.execute(sql, params)
        cols = [d[0] for d in result.description]
        rows = result.fetchall()
        return {
            "columns": cols,
            "rows": [dict(zip(cols, row)) for row in rows],
            "row_count": len(rows),
            "truncated": len(rows) >= min(req.limit, 500),
            "sql": sql.strip(),
        }
    except Exception:
        log.exception("DuckDB error in execute_query")
        raise HTTPException(status_code=500, detail="Query execution error")


@router.get("/dimensions")
async def get_dimensions():
    """Return available dimensions and filter options for the query builder."""
    try:
        con = get_db()

        # Get distinct states - only valid US states/territories
        valid_states = (
            "AL",
            "AK",
            "AZ",
            "AR",
            "CA",
            "CO",
            "CT",
            "DC",
            "DE",
            "FL",
            "GA",
            "HI",
            "ID",
            "IL",
            "IN",
            "IA",
            "KS",
            "KY",
            "LA",
            "ME",
            "MD",
            "MA",
            "MI",
            "MN",
            "MS",
            "MO",
            "MT",
            "NE",
            "NV",
            "NH",
            "NJ",
            "NM",
            "NY",
            "NC",
            "ND",
            "OH",
            "OK",
            "OR",
            "PA",
            "PR",
            "RI",
            "SC",
            "SD",
            "TN",
            "TX",
            "UT",
            "VT",
            "VA",
            "VI",
            "WA",
            "WV",
            "WI",
            "WY",
            "GU",
            "AS",
            "MP",
        )
        state_placeholders = ", ".join(
            f"${i + 1}" for i in range(len(valid_states))
        )
        states = [
            r[0]
            for r in con.execute(f"""
            SELECT DISTINCT state FROM nppes
            WHERE state IN ({state_placeholders})
            ORDER BY state
        """, list(valid_states)).fetchall()
        ]

        # Get HCPCS prefix distribution (top level)
        hcpcs_prefixes = [
            {"prefix": r[0], "count": r[1], "spending": r[2]}
            for r in con.execute("""
                SELECT LEFT(HCPCS_CODE, 1) AS prefix,
                       COUNT(DISTINCT HCPCS_CODE) AS cnt,
                       SUM(TOTAL_PAID) AS spending
                FROM medicaid
                GROUP BY 1 ORDER BY spending DESC
            """).fetchall()
        ]

        # Get years
        years = [
            r[0]
            for r in con.execute("""
            SELECT DISTINCT SUBSTRING(CLAIM_FROM_MONTH, 1, 4) AS yr
            FROM medicaid ORDER BY yr
        """).fetchall()
        ]

        return {
            "states": states,
            "years": years,
            "hcpcs_prefixes": hcpcs_prefixes,
            "provider_types": sorted(VALID_PROVIDER_TYPES),
            "entity_classes": sorted(VALID_ENTITY_CLASSES),
            "group_by_options": [
                {"id": "billing_state", "label": "Billing State"},
                {"id": "servicing_state", "label": "Servicing State"},
                {"id": "hcpcs_code", "label": "HCPCS Code"},
                {"id": "year", "label": "Year"},
                {"id": "month", "label": "Month"},
                {"id": "provider_type", "label": "Provider Type"},
                {"id": "entity_class", "label": "Entity Class (Org/Individual)"},
                {"id": "billing_npi", "label": "Billing Provider"},
                {"id": "servicing_npi", "label": "Servicing Provider"},
            ],
            "sort_options": sorted(VALID_SORT_BY),
            "spending_categories": list(SPENDING_CATEGORIES.keys()),
        }
    except Exception:
        log.exception("DuckDB error in get_dimensions")
        raise HTTPException(status_code=500, detail="Database error")
