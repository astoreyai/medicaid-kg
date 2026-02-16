"""Gini coefficient and HHI concentration scoring."""

import logging
import numpy as np
from backend.graph.store import get_graph
from backend.graph.models import MedEntityType

log = logging.getLogger(__name__)


def _gini(values: np.ndarray) -> float:
    """Compute Gini coefficient."""
    if len(values) == 0 or np.sum(values) == 0:
        return 0.0
    sorted_vals = np.sort(values)
    n = len(sorted_vals)
    index = np.arange(1, n + 1)
    return float(
        (2 * np.sum(index * sorted_vals) - (n + 1) * np.sum(sorted_vals))
        / (n * np.sum(sorted_vals))
    )


def _hhi(values: np.ndarray) -> float:
    """Compute Herfindahl-Hirschman Index (0-10000 scale)."""
    if len(values) == 0 or np.sum(values) == 0:
        return 0.0
    shares = values / np.sum(values)
    return float(np.sum((shares * 100) ** 2))


def run(metric: str = "spending", entity_type: str = "state") -> dict:
    """Compute concentration metrics across entities.

    Args:
        metric: 'spending' | 'j9_spending' | 'survivorship_spending'
        entity_type: 'state' | 'provider'
    """
    G = get_graph()

    if entity_type == "state":
        return _state_equity(G, metric)
    elif entity_type == "provider":
        return _provider_equity(G, metric)
    else:
        return {"error": f"Unknown entity_type: {entity_type}"}


def _state_equity(G, metric: str) -> dict:
    """Equity analysis across states."""
    metric_key = {
        "spending": "total_paid",
        "j9_spending": "j9_spending",
        "survivorship_spending": "survivorship_spending",
    }.get(metric, "total_paid")

    state_values = {}
    for node_id, data in G.nodes(data=True):
        if data.get("entity_type") != MedEntityType.STATE.value:
            continue
        state_values[data.get("label", node_id)] = data.get(metric_key, 0)

    values = np.array(list(state_values.values()))
    values = values[values > 0]  # filter zeros

    sorted_states = sorted(state_values.items(), key=lambda x: x[1], reverse=True)

    return {
        "metric": metric,
        "entity_type": "state",
        "n_entities": len(values),
        "gini": round(_gini(values), 4),
        "hhi": round(_hhi(values), 2),
        "total": float(np.sum(values)),
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "std": float(np.std(values)),
        "top_10": [{"state": s, metric: float(v)} for s, v in sorted_states[:10]],
        "bottom_10": [{"state": s, metric: float(v)} for s, v in sorted_states[-10:]],
        "concentration": "high"
        if _hhi(values) > 2500
        else ("moderate" if _hhi(values) > 1500 else "low"),
    }


def _provider_equity(G, metric: str) -> dict:
    """Equity analysis across providers (by state)."""
    by_state = {}

    for node_id, data in G.nodes(data=True):
        if data.get("entity_type") != MedEntityType.PROVIDER.value:
            continue
        state = data.get("state", "Unknown")
        spending = data.get("total_paid", 0)
        if state not in by_state:
            by_state[state] = []
        by_state[state].append(spending)

    state_metrics = {}
    for state, values in by_state.items():
        arr = np.array(values)
        state_metrics[state] = {
            "n_providers": len(arr),
            "gini": round(_gini(arr), 4),
            "hhi": round(_hhi(arr), 2),
            "total": float(np.sum(arr)),
            "mean": float(np.mean(arr)),
        }

    return {
        "metric": metric,
        "entity_type": "provider",
        "n_states": len(state_metrics),
        "by_state": state_metrics,
    }
