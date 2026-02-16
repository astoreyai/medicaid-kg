"""Serialize NetworkX graph to React Flow JSON format."""

import math
import networkx as nx
from backend.graph.models import MedEntityType, MedRelationType


def graph_to_react_flow(
    G: nx.DiGraph,
    entity_types: list[str] | None = None,
    min_spending: float = 0,
    state: str | None = None,
    domain: str | None = None,
    limit: int = 500,
    offset: int = 0,
) -> dict:
    """Convert a NetworkX (sub)graph to React Flow nodes + edges JSON.

    Returns: { nodes: [...], edges: [...], total_nodes, total_edges }
    """
    # Filter nodes
    filtered_nodes = []
    for node_id, data in G.nodes(data=True):
        et = data.get("entity_type", "")

        if entity_types and et not in entity_types:
            continue
        if min_spending > 0 and data.get("total_paid", 0) < min_spending:
            continue
        if state and et == MedEntityType.PROVIDER.value and data.get("state") != state:
            continue
        if domain and et == MedEntityType.HCPCS.value and data.get("domain") != domain:
            continue

        filtered_nodes.append((node_id, data))

    total_nodes = len(filtered_nodes)

    # Paginate
    page_nodes = filtered_nodes[offset : offset + limit]
    page_node_ids = {n[0] for n in page_nodes}

    # Build React Flow nodes
    rf_nodes = []
    for i, (node_id, data) in enumerate(page_nodes):
        et = data.get("entity_type", "")
        rf_node = {
            "id": node_id,
            "type": _node_type(et),
            "position": {"x": (i % 20) * 200, "y": (i // 20) * 150},
            "data": {
                "label": data.get("label", node_id),
                "entityType": et,
                **{
                    k: _serialize_value(v)
                    for k, v in data.items()
                    if k not in ("entity_type",)
                },
            },
        }
        rf_nodes.append(rf_node)

    # Build React Flow edges (only between visible nodes)
    rf_edges = []
    edge_count = 0
    for src, tgt, data in G.edges(data=True):
        if src in page_node_ids and tgt in page_node_ids:
            rf_edge = {
                "id": f"e-{src}-{tgt}",
                "source": src,
                "target": tgt,
                "type": _edge_type(data.get("relation", "")),
                "data": {
                    "relation": data.get("relation", ""),
                    **{
                        k: _serialize_value(v)
                        for k, v in data.items()
                        if k != "relation"
                    },
                },
                "animated": data.get("total_paid", 0) > 1_000_000,
            }
            rf_edges.append(rf_edge)
            edge_count += 1

    return {
        "nodes": rf_nodes,
        "edges": rf_edges,
        "total_nodes": total_nodes,
        "total_edges": edge_count,
        "limit": limit,
        "offset": offset,
    }


MAX_NEIGHBORHOOD_NODES = 2000


def neighborhood_to_react_flow(G: nx.DiGraph, node_id: str, depth: int = 2) -> dict:
    """Extract N-hop neighborhood and serialize to React Flow."""
    if node_id not in G:
        return {"nodes": [], "edges": [], "total_nodes": 0, "total_edges": 0}

    # BFS to depth with node cap to prevent memory explosion
    visited = {node_id}
    frontier = {node_id}
    for _ in range(depth):
        next_frontier = set()
        for n in frontier:
            for neighbor in set(G.successors(n)) | set(G.predecessors(n)):
                if neighbor not in visited:
                    visited.add(neighbor)
                    next_frontier.add(neighbor)
                    if len(visited) >= MAX_NEIGHBORHOOD_NODES:
                        break
            if len(visited) >= MAX_NEIGHBORHOOD_NODES:
                break
        frontier = next_frontier
        if len(visited) >= MAX_NEIGHBORHOOD_NODES:
            break

    subgraph = G.subgraph(visited)
    return graph_to_react_flow(subgraph, limit=len(visited))


def shortest_path_to_react_flow(G: nx.DiGraph, source: str, target: str) -> dict:
    """Find shortest path and serialize."""
    try:
        path = nx.shortest_path(G.to_undirected(), source, target)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {
            "nodes": [],
            "edges": [],
            "path": [],
            "total_nodes": 0,
            "total_edges": 0,
        }

    subgraph = G.subgraph(path)
    result = graph_to_react_flow(subgraph, limit=len(path))
    result["path"] = path
    return result


def _node_type(entity_type: str) -> str:
    """Map entity type to React Flow custom node type name."""
    mapping = {
        "provider": "providerNode",
        "hcpcs": "hcpcsNode",
        "state": "stateNode",
        "domain": "domainNode",
        "drug_class": "drugClassNode",
        "cancer_type": "cancerTypeNode",
        "metro": "metroNode",
        "provider_type": "providerTypeNode",
    }
    return mapping.get(entity_type, "default")


def _edge_type(relation: str) -> str:
    """Map relation type to React Flow custom edge type name."""
    if relation == MedRelationType.BILLS.value:
        return "billingEdge"
    if relation == MedRelationType.LOCATED_IN.value:
        return "locationEdge"
    return "classificationEdge"


def _serialize_value(v):
    """Ensure values are JSON-serializable."""
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return 0
        return round(v, 2)
    return v
