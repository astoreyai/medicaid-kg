"""Mann-Kendall trend detection on monthly time series."""

import logging
import numpy as np
from backend.data.connection import get_db
from backend.data.taxonomies import DOMAINS

log = logging.getLogger(__name__)


def _mann_kendall(x: np.ndarray) -> dict:
    """Simple Mann-Kendall trend test.

    Returns: { trend, p_value, tau, slope (Sen's slope) }
    """
    n = len(x)
    if n < 4:
        return {"trend": "insufficient_data", "p_value": 1.0, "tau": 0.0, "slope": 0.0}

    # S statistic
    s = 0
    for i in range(n - 1):
        for j in range(i + 1, n):
            diff = x[j] - x[i]
            if diff > 0:
                s += 1
            elif diff < 0:
                s -= 1

    # Variance
    var_s = n * (n - 1) * (2 * n + 5) / 18.0

    # Z statistic
    if s > 0:
        z = (s - 1) / np.sqrt(var_s)
    elif s < 0:
        z = (s + 1) / np.sqrt(var_s)
    else:
        z = 0

    # Two-sided p-value (normal approximation)
    from scipy.stats import norm

    p_value = 2 * (1 - norm.cdf(abs(z)))

    # Kendall's tau
    tau = s / (n * (n - 1) / 2)

    # Sen's slope
    slopes = []
    for i in range(n - 1):
        for j in range(i + 1, n):
            if j != i:
                slopes.append((x[j] - x[i]) / (j - i))
    slope = float(np.median(slopes)) if slopes else 0.0

    if p_value < 0.05:
        trend = "increasing" if s > 0 else "decreasing"
    else:
        trend = "no_trend"

    return {
        "trend": trend,
        "p_value": round(p_value, 6),
        "tau": round(tau, 4),
        "slope": round(slope, 4),
        "n_observations": n,
    }


def run(state: str | None = None, domain: str | None = None) -> dict:
    """Run trend analysis on monthly spending series.

    Can filter by state and/or survivorship domain.
    """
    import re

    con = get_db()

    where_clauses: list[str] = []
    params: list = []

    if state:
        # Validate state is a 2-letter code
        if not re.match(r"^[A-Z]{2}$", state):
            return {"error": "Invalid state code"}
        params.append(state)
        where_clauses.append(f"n.state = ${len(params)}")

    if domain and domain in DOMAINS:
        codes = DOMAINS[domain]
        placeholders = ", ".join(f"${len(params) + i + 1}" for i in range(len(codes)))
        params.extend(codes)
        where_clauses.append(f"p.HCPCS_CODE IN ({placeholders})")

    where = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

    sql = f"""
    SELECT
        p.CLAIM_FROM_MONTH AS month,
        SUM(p.TOTAL_PAID) AS total_paid,
        SUM(p.TOTAL_CLAIMS) AS total_claims
    FROM medicaid p
    LEFT JOIN nppes n ON p.BILLING_PROVIDER_NPI_NUM = n.npi
    {where}
    GROUP BY 1
    ORDER BY 1
    """

    rows = con.execute(sql, params).fetchall()
    if not rows:
        return {"error": "No data for the specified filters"}

    months = [r[0] for r in rows]
    spending = np.array([float(r[1] or 0) for r in rows])
    claims = np.array([float(r[2] or 0) for r in rows])

    spending_trend = _mann_kendall(spending)
    claims_trend = _mann_kendall(claims)

    # COVID ITS split (March 2020)
    covid_idx = None
    for i, m in enumerate(months):
        if m >= "2020-03":
            covid_idx = i
            break

    pre_covid = None
    post_covid = None
    if covid_idx and covid_idx > 3 and len(spending) - covid_idx > 3:
        pre_covid = _mann_kendall(spending[:covid_idx])
        post_covid = _mann_kendall(spending[covid_idx:])

    return {
        "filters": {"state": state, "domain": domain},
        "n_months": len(months),
        "date_range": {"start": months[0], "end": months[-1]},
        "spending_trend": spending_trend,
        "claims_trend": claims_trend,
        "pre_covid_trend": pre_covid,
        "post_covid_trend": post_covid,
        "series": [
            {"month": m, "spending": float(s), "claims": int(c)}
            for m, s, c in zip(months, spending, claims)
        ],
    }
