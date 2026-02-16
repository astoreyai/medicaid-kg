"""In-memory graph singleton with persistence and cached stats."""

import hashlib
import hmac
import pickle
import logging
import threading
import networkx as nx

from backend.config import GRAPH_PICKLE
from backend.graph.builder import build_graph

# HMAC key for pickle integrity (not secrecy - prevents accidental corruption / tampering)
_PICKLE_HMAC_KEY = b"hhs-kg-graph-integrity-check"

log = logging.getLogger(__name__)

_graph: nx.DiGraph | None = None
_cached_stats: dict | None = None
_cached_kpis: dict | None = None
_search_index: list[dict] | None = None
_lock = threading.Lock()


def get_graph() -> nx.DiGraph:
    """Get the in-memory graph, building or loading from pickle if needed (thread-safe)."""
    global _graph
    with _lock:
        if _graph is None:
            _graph = load_or_build()
            _precompute()
    return _graph


def _compute_hmac(data: bytes) -> str:
    """Compute HMAC-SHA256 for pickle integrity."""
    return hmac.new(_PICKLE_HMAC_KEY, data, hashlib.sha256).hexdigest()


def load_or_build() -> nx.DiGraph:
    """Load graph from pickle if available, otherwise build from DuckDB."""
    sig_path = GRAPH_PICKLE.with_suffix(".sig")

    if GRAPH_PICKLE.exists():
        log.info(f"Loading graph from {GRAPH_PICKLE}")
        with open(GRAPH_PICKLE, "rb") as f:
            data = f.read()

        # Verify HMAC integrity
        if sig_path.exists():
            expected_sig = sig_path.read_text().strip()
            actual_sig = _compute_hmac(data)
            if not hmac.compare_digest(expected_sig, actual_sig):
                log.warning("Pickle HMAC mismatch! File may be tampered. Rebuilding...")
            else:
                G = pickle.loads(data)
                if not isinstance(G, nx.DiGraph) or G.number_of_nodes() == 0:
                    log.warning("Pickle invalid or empty, rebuilding from DuckDB...")
                else:
                    log.info(f"Loaded: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
                    return G
        else:
            log.warning("No pickle signature found. Rebuilding from DuckDB for safety...")

    log.info("No valid cached graph, building from DuckDB...")
    G = build_graph()
    save_graph(G)
    return G


def _precompute():
    """Pre-compute stats, KPIs, and search index at load time."""
    global _cached_stats, _cached_kpis, _search_index
    G = _graph
    if G is None:
        return

    log.info("Pre-computing graph stats, KPIs, search index...")

    # Stats
    entity_counts: dict[str, int] = {}
    for _, data in G.nodes(data=True):
        et = data.get("entity_type", "unknown")
        entity_counts[et] = entity_counts.get(et, 0) + 1

    edge_counts: dict[str, int] = {}
    for _, _, data in G.edges(data=True):
        rt = data.get("relation", "unknown")
        edge_counts[rt] = edge_counts.get(rt, 0) + 1

    _cached_stats = {
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
        "entity_counts": entity_counts,
        "edge_counts": edge_counts,
        "density": nx.density(G),
        "weakly_connected_components": nx.number_weakly_connected_components(G),
    }

    # KPIs
    total_spending = 0
    total_providers = 0
    total_j9 = 0
    state_count = 0
    for _, data in G.nodes(data=True):
        et = data.get("entity_type", "")
        if et == "provider":
            total_spending += data.get("total_paid", 0)
            total_providers += 1
        elif et == "state":
            total_j9 += data.get("j9_spending", 0)
            state_count += 1

    _cached_kpis = {
        "total_providers": total_providers,
        "total_spending": total_spending,
        "total_j9_spending": total_j9,
        "states_covered": state_count,
        "graph": _cached_stats,
    }

    # Search index - pre-build lowercase lookup with rich metadata
    _search_index = []
    for node_id, data in G.nodes(data=True):
        label = str(data.get("label", "")).lower()
        code = str(data.get("code", "")).lower()
        npi = str(data.get("npi", "")).lower()
        drug_name = str(data.get("drug_name", "")).lower()
        city = str(data.get("city", "")).lower()
        _search_index.append(
            {
                "node_id": node_id,
                "label": data.get("label", node_id),
                "label_lower": label,
                "code_lower": code,
                "npi_lower": npi,
                "drug_name_lower": drug_name,
                "city_lower": city,
                "entity_type": data.get("entity_type", ""),
                "total_paid": data.get("total_paid", 0),
                # Provider-specific fields
                "npi": data.get("npi", ""),
                "state": data.get("state", ""),
                "city": data.get("city", ""),
                "provider_type": data.get("provider_type", ""),
                "entity_class": data.get("entity_class", ""),
                # HCPCS-specific fields
                "code": data.get("code", ""),
                "domain": data.get("domain", ""),
                "drug_class": data.get("drug_class", ""),
            }
        )

    log.info(f"Pre-computed: {len(_search_index)} search entries, stats cached")


def save_graph(G: nx.DiGraph):
    """Persist graph to pickle with HMAC signature."""
    GRAPH_PICKLE.parent.mkdir(parents=True, exist_ok=True)
    data = pickle.dumps(G, protocol=pickle.HIGHEST_PROTOCOL)
    with open(GRAPH_PICKLE, "wb") as f:
        f.write(data)
    # Write HMAC signature alongside
    sig_path = GRAPH_PICKLE.with_suffix(".sig")
    sig_path.write_text(_compute_hmac(data))
    log.info(f"Saved graph to {GRAPH_PICKLE} with integrity signature")


def reload_graph() -> nx.DiGraph:
    """Force rebuild from DuckDB."""
    global _graph, _cached_stats, _cached_kpis, _search_index
    with _lock:
        log.info("Force rebuilding graph...")
        _cached_stats = None
        _cached_kpis = None
        _search_index = None
        _graph = build_graph()
        save_graph(_graph)
        _precompute()
    return _graph


def graph_stats() -> dict:
    """Return cached graph statistics (O(1))."""
    if _cached_stats is None:
        get_graph()  # triggers precompute
    return _cached_stats  # type: ignore


def graph_kpis() -> dict:
    """Return cached KPIs (O(1))."""
    if _cached_kpis is None:
        get_graph()
    return _cached_kpis  # type: ignore


def get_search_index() -> list[dict]:
    """Return pre-built search index."""
    if _search_index is None:
        get_graph()
    return _search_index  # type: ignore
