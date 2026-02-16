#!/usr/bin/env python3
"""Pre-compute and cache all expensive DuckDB queries as JSON files.

Eliminates runtime parquet scans - API serves from cached JSON.

Usage:
    python -m scripts.warm_cache
"""

import sys
import json
import time
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.data.connection import get_connection
from backend.data.queries import (
    state_spending_summary,
    provider_scatter,
    billing_arcs,
    timeline_series,
    provider_detail,
    provider_timeline,
    hcpcs_detail,
    state_domain_breakdown,
)
from backend.data.taxonomies import (
    DOMAINS,
    DRUG_CLASS,
    STATE_TYPOLOGY,
    SPENDING_CATEGORIES,
)
from backend.config import KG_ROOT

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

CACHE_DIR = KG_ROOT / "data" / "cache"


def save_cache(name: str, data):
    """Save data as JSON cache file."""
    path = CACHE_DIR / f"{name}.json"
    with open(path, "w") as f:
        json.dump(data, f, default=str)
    size_kb = path.stat().st_size / 1024
    log.info(f"  Cached {name}: {size_kb:.0f} KB")


def query_to_dicts(con, query: tuple[str, list], cols: list[str]) -> list[dict]:
    """Execute parameterized query and return list of dicts."""
    sql, params = query
    rows = con.execute(sql, params).fetchall()
    return [dict(zip(cols, row)) for row in rows]


def main():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    con = get_connection()
    t0 = time.time()

    log.info("=" * 60)
    log.info("Warming cache - pre-computing all DuckDB queries")
    log.info("=" * 60)

    # 1. State spending summary (choropleth) - ALL categories
    log.info("1/9 State spending summary (all categories)...")
    t = time.time()
    rows = con.execute(*state_spending_summary()).fetchall()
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
        d = dict(zip(cols, row))
        st = d["state"]
        if st:
            typology = STATE_TYPOLOGY.get(st, {})
            entry = {"state": st}
            for k, v in d.items():
                if k == "state":
                    continue
                entry[k] = float(v) if v is not None else 0.0
            entry["model_type"] = typology.get("model_type", "Unknown")
            entry["expansion_status"] = typology.get("expansion_status", "Unknown")
            entry["composite_score"] = typology.get("composite_score", 0.0)
            state_data[st] = entry
    save_cache("states", {"states": state_data})
    log.info(
        f"  {len(state_data)} states with {len(cat_cols)} categories in {time.time() - t:.1f}s"
    )

    # 2. National timeline
    log.info("2/9 National timeline...")
    t = time.time()
    rows = con.execute(*timeline_series()).fetchall()
    cols = [
        "month",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
        "provider_count",
    ]
    save_cache("timeline_national", query_to_dicts(con, timeline_series(), cols))

    log.info(f"  {len(rows)} months in {time.time() - t:.1f}s")

    # 3. Per-state timelines (top 20 states)
    log.info("3/9 Per-state timelines (top 20)...")
    t = time.time()
    top_states = sorted(
        state_data.items(), key=lambda x: x[1].get("total_paid", 0), reverse=True
    )[:20]
    for st, _ in top_states:
        rows = con.execute(*timeline_series(state=st)).fetchall()
        data = [dict(zip(cols, row)) for row in rows]
        save_cache(f"timeline_{st}", data)
    log.info(f"  20 state timelines in {time.time() - t:.1f}s")

    # 4. Billing arcs (national)
    log.info("4/9 Billing arcs (national)...")
    t = time.time()
    rows = con.execute(*billing_arcs()).fetchall()
    arc_cols = ["billing_state", "servicing_state", "total_paid", "total_claims"]
    save_cache("arcs_national", [dict(zip(arc_cols, row)) for row in rows])
    log.info(f"  {len(rows)} arcs in {time.time() - t:.1f}s")

    # 5. Arcs by drug class
    log.info("5/9 Arcs by drug class...")
    t = time.time()
    for cls_name, codes in DRUG_CLASS.items():
        if not codes:
            continue
        rows = con.execute(*billing_arcs(drug_class_codes=codes)).fetchall()
        save_cache(f"arcs_{cls_name}", [dict(zip(arc_cols, row)) for row in rows])
    log.info(f"  Drug class arcs in {time.time() - t:.1f}s")

    # 6. Top HCPCS codes detail (top 50 by spending)
    log.info("6/9 Top HCPCS code details...")
    t = time.time()
    hcpcs_sql = """
    SELECT HCPCS_CODE, SUM(TOTAL_PAID) AS total_paid
    FROM medicaid
    GROUP BY 1
    ORDER BY 2 DESC
    LIMIT 50
    """
    top_codes = [row[0] for row in con.execute(hcpcs_sql).fetchall()]
    hcpcs_cols = [
        "state",
        "year",
        "provider_count",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]
    for code in top_codes:
        rows = con.execute(*hcpcs_detail(code)).fetchall()
        save_cache(f"hcpcs_{code}", [dict(zip(hcpcs_cols, row)) for row in rows])
    log.info(f"  {len(top_codes)} codes in {time.time() - t:.1f}s")

    # 7. Provider scatter by state (top 10 states)
    log.info("7/9 Provider scatter (top 10 states)...")
    t = time.time()
    prov_cols = [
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
    for st, _ in top_states[:10]:
        sql, params = provider_scatter(state=st)
        rows = con.execute(sql + " LIMIT 5000", params).fetchall()
        save_cache(f"providers_{st}", [dict(zip(prov_cols, row)) for row in rows])
    log.info(f"  10 state provider lists in {time.time() - t:.1f}s")

    # 8. State x domain breakdowns (all states x all domains)
    log.info("8/9 State x domain breakdowns (top 20 states)...")
    t = time.time()
    sd_cols = [
        "hcpcs_code",
        "year",
        "provider_count",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]
    for st, _ in top_states:
        for domain_name, codes in DOMAINS.items():
            rows = con.execute(*state_domain_breakdown(st, codes)).fetchall()
            if rows:
                save_cache(
                    f"state_domain_{st}_{domain_name}",
                    [dict(zip(sd_cols, row)) for row in rows],
                )
    log.info(f"  State x domain in {time.time() - t:.1f}s")

    # 9. Top provider details (top 100 by spending from graph)
    log.info("9/9 Top provider details...")
    t = time.time()
    top_prov_sql = """
    SELECT BILLING_PROVIDER_NPI_NUM, SUM(TOTAL_PAID) AS total_paid
    FROM medicaid
    GROUP BY 1
    ORDER BY 2 DESC
    LIMIT 100
    """
    top_npis = [row[0] for row in con.execute(top_prov_sql).fetchall()]
    prov_detail_cols = [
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
    tl_cols = ["month", "total_paid", "total_claims", "total_beneficiaries"]
    for npi in top_npis:
        rows = con.execute(*provider_detail(npi)).fetchall()
        save_cache(
            f"provider_{npi}", [dict(zip(prov_detail_cols, row)) for row in rows]
        )
        rows = con.execute(*provider_timeline(npi)).fetchall()
        save_cache(f"provider_tl_{npi}", [dict(zip(tl_cols, row)) for row in rows])
    log.info(f"  {len(top_npis)} providers in {time.time() - t:.1f}s")

    con.close()

    # Write cache manifest
    cache_files = sorted(CACHE_DIR.glob("*.json"))
    total_size = sum(f.stat().st_size for f in cache_files)
    manifest = {
        "files": len(cache_files),
        "total_size_mb": round(total_size / 1e6, 1),
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_cache("_manifest", manifest)

    total_time = time.time() - t0
    log.info(
        f"\nDone! {len(cache_files)} cache files, {total_size / 1e6:.1f} MB, {total_time:.0f}s total"
    )


if __name__ == "__main__":
    main()
