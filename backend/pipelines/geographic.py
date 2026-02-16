"""Geographic analysis: service area and desert identification."""

import logging
from collections import defaultdict
from backend.graph.store import get_graph
from backend.graph.models import MedEntityType
from backend.data.taxonomies import STATE_TYPOLOGY

log = logging.getLogger(__name__)


def run(provider_type: str = "Oncology", min_providers: int = 5) -> dict:
    """Identify service deserts and analyze geographic distribution.

    A 'desert' is a state with fewer than min_providers of the given type.
    """
    G = get_graph()

    # Count providers by state and type
    state_providers = defaultdict(lambda: defaultdict(int))
    state_spending = defaultdict(lambda: defaultdict(float))

    for node_id, data in G.nodes(data=True):
        if data.get("entity_type") != MedEntityType.PROVIDER.value:
            continue
        state = data.get("state")
        ptype = data.get("provider_type", "Other")
        if state:
            state_providers[state][ptype] += 1
            state_spending[state][ptype] += data.get("total_paid", 0)

    # Identify deserts
    deserts = []
    adequate = []
    all_states = set(state_providers.keys()) | set(STATE_TYPOLOGY.keys())

    for state in sorted(all_states):
        count = state_providers.get(state, {}).get(provider_type, 0)
        spending = state_spending.get(state, {}).get(provider_type, 0)
        typology = STATE_TYPOLOGY.get(state, {})

        info = {
            "state": state,
            "provider_count": count,
            "total_spending": spending,
            "model_type": typology.get("model_type", "Unknown"),
            "expansion_status": typology.get("expansion_status", "Unknown"),
        }

        if count < min_providers:
            deserts.append(info)
        else:
            adequate.append(info)

    # Per-capita proxy (using provider count as denominator since we lack population)
    total_type_providers = sum(
        state_providers[s].get(provider_type, 0) for s in state_providers
    )
    total_type_spending = sum(
        state_spending[s].get(provider_type, 0) for s in state_spending
    )

    return {
        "provider_type": provider_type,
        "min_providers_threshold": min_providers,
        "desert_count": len(deserts),
        "adequate_count": len(adequate),
        "deserts": deserts,
        "adequate": adequate[:10],
        "national_summary": {
            "total_providers": total_type_providers,
            "total_spending": total_type_spending,
            "states_with_providers": len(
                [
                    s
                    for s in state_providers
                    if state_providers[s].get(provider_type, 0) > 0
                ]
            ),
        },
        "expansion_analysis": {
            "expansion_deserts": len(
                [d for d in deserts if d["expansion_status"] == "Expansion"]
            ),
            "non_expansion_deserts": len(
                [d for d in deserts if d["expansion_status"] == "Non-Expansion"]
            ),
        },
    }
