"""Community detection, centrality, and fast search using pre-built index."""

import logging
import networkx as nx

from backend.graph.store import get_search_index

log = logging.getLogger(__name__)


def detect_communities(G: nx.DiGraph, resolution: float = 1.0) -> dict:
    """Run Louvain community detection on the undirected projection."""
    undirected = G.to_undirected()
    communities = nx.community.louvain_communities(
        undirected, resolution=resolution, seed=42
    )

    result = {
        "communities": {},
        "node_community": {},
        "num_communities": len(communities),
    }

    for i, community in enumerate(communities):
        cid = f"community_{i}"
        result["communities"][cid] = list(community)
        for node_id in community:
            result["node_community"][node_id] = cid

    partition = [{n for n in c} for c in communities]
    result["modularity"] = nx.community.modularity(undirected, partition)

    log.info(
        f"Found {len(communities)} communities, modularity={result['modularity']:.4f}"
    )
    return result


def compute_centrality(G: nx.DiGraph, top_n: int = 50) -> dict:
    """Compute centrality measures. Returns top_n nodes for each metric."""
    # Degree centrality
    degree = nx.degree_centrality(G)
    top_degree = sorted(degree.items(), key=lambda x: x[1], reverse=True)[:top_n]

    # Betweenness (sample for performance)
    n_nodes = G.number_of_nodes()
    k = min(500, n_nodes)
    betweenness = nx.betweenness_centrality(G, k=k, seed=42)
    top_betweenness = sorted(betweenness.items(), key=lambda x: x[1], reverse=True)[
        :top_n
    ]

    # PageRank
    pagerank = nx.pagerank(G, alpha=0.85, max_iter=100)
    top_pagerank = sorted(pagerank.items(), key=lambda x: x[1], reverse=True)[:top_n]

    return {
        "degree": [{"node": n, "score": round(s, 6)} for n, s in top_degree],
        "betweenness": [{"node": n, "score": round(s, 6)} for n, s in top_betweenness],
        "pagerank": [{"node": n, "score": round(s, 6)} for n, s in top_pagerank],
    }


def search_nodes(G: nx.DiGraph, query: str, limit: int = 20) -> list[dict]:
    """Fast search using pre-built index (O(n) scan over pre-lowered strings)."""
    q = query.lower()
    index = get_search_index()
    results = []

    for entry in index:
        score = 0
        if q == entry["code_lower"] or q == entry["npi_lower"]:
            score = 100
        elif entry["label_lower"].startswith(q):
            score = 80
        elif q in entry["drug_name_lower"] and entry["drug_name_lower"]:
            score = 70
        elif q in entry["label_lower"]:
            score = 60
        elif entry["code_lower"].startswith(q):
            score = 50
        elif q in entry.get("city_lower", ""):
            score = 40

        if score > 0:
            results.append(
                {
                    "node_id": entry["node_id"],
                    "label": entry["label"],
                    "entity_type": entry["entity_type"],
                    "score": score,
                    "total_paid": entry["total_paid"],
                    # Provider-specific
                    "npi": entry.get("npi", ""),
                    "state": entry.get("state", ""),
                    "city": entry.get("city", ""),
                    "provider_type": entry.get("provider_type", ""),
                    "entity_class": entry.get("entity_class", ""),
                    # HCPCS-specific
                    "code": entry.get("code", ""),
                    "domain": entry.get("domain", ""),
                    "drug_class": entry.get("drug_class", ""),
                }
            )

    results.sort(key=lambda x: (-x["score"], -x.get("total_paid", 0)))
    return results[:limit]
