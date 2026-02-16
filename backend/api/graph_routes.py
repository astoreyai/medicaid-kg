"""Graph API routes: subgraph, neighborhood, search, clusters, metrics."""

import logging
from fastapi import APIRouter, Query, HTTPException
from backend.graph.store import get_graph, graph_stats
from backend.graph.serializers import (
    graph_to_react_flow,
    neighborhood_to_react_flow,
    shortest_path_to_react_flow,
)
from backend.graph.community import detect_communities, compute_centrality, search_nodes

log = logging.getLogger(__name__)
router = APIRouter()


def _validate_state(state: str) -> None:
    if not (len(state) == 2 and state.isalpha() and state.isupper()):
        raise HTTPException(
            status_code=400, detail="Invalid state code: must be 2 uppercase letters"
        )


def _validate_node_id(node_id: str) -> None:
    """Validate that node_id is not empty and doesn't contain injection patterns."""
    if not node_id or not node_id.strip():
        raise HTTPException(status_code=400, detail="Node ID cannot be empty")
    if len(node_id) > 256:
        raise HTTPException(status_code=400, detail="Node ID too long (max 256 chars)")


@router.get("/full")
async def get_full_graph(
    entity_types: str | None = Query(
        None,
        description="Comma-separated: provider,hcpcs,state,domain,drug_class,cancer_type",
    ),
    min_spending: float = Query(0, description="Minimum total_paid filter"),
    state: str | None = Query(None, description="Filter providers by state"),
    domain: str | None = Query(None, description="Filter HCPCS by survivorship domain"),
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
):
    """Full graph in React Flow format (paginated, filterable)."""
    if state is not None:
        _validate_state(state)

    valid_entity_types = {
        "provider",
        "hcpcs",
        "state",
        "domain",
        "drug_class",
        "cancer_type",
    }
    types = None
    if entity_types:
        types = [t.strip() for t in entity_types.split(",")]
        invalid = [t for t in types if t not in valid_entity_types]
        if invalid:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid entity types: {invalid}. Valid types: {sorted(valid_entity_types)}",
            )

    try:
        G = get_graph()
        return graph_to_react_flow(
            G,
            entity_types=types,
            min_spending=min_spending,
            state=state,
            domain=domain,
            limit=limit,
            offset=offset,
        )
    except Exception:
        log.exception("Error in get_full_graph")
        raise HTTPException(status_code=500, detail="Graph error")


@router.get("/neighborhood/{node_id:path}")
async def get_neighborhood(
    node_id: str,
    depth: int = Query(2, ge=1, le=4),
):
    """N-hop subgraph around a node."""
    _validate_node_id(node_id)

    try:
        G = get_graph()
        if node_id not in G:
            raise HTTPException(status_code=404, detail=f"Node not found: {node_id}")
        return neighborhood_to_react_flow(G, node_id, depth=depth)
    except HTTPException:
        raise
    except Exception:
        log.exception("Error in get_neighborhood")
        raise HTTPException(status_code=500, detail="Graph error")


@router.get("/path/{source:path}/{target:path}")
async def get_shortest_path(source: str, target: str):
    """Shortest path between two nodes."""
    _validate_node_id(source)
    _validate_node_id(target)

    try:
        G = get_graph()
        if source not in G:
            raise HTTPException(
                status_code=404, detail=f"Source node not found: {source}"
            )
        if target not in G:
            raise HTTPException(
                status_code=404, detail=f"Target node not found: {target}"
            )
        return shortest_path_to_react_flow(G, source, target)
    except HTTPException:
        raise
    except Exception:
        log.exception("Error in get_shortest_path")
        raise HTTPException(status_code=500, detail="Graph error")


@router.get("/search")
async def search(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(20, ge=1, le=100),
):
    """Full-text node search."""
    try:
        G = get_graph()
        return search_nodes(G, q, limit=limit)
    except Exception:
        log.exception("Error in search")
        raise HTTPException(status_code=500, detail="Search error")


@router.get("/clusters")
async def get_clusters(
    resolution: float = Query(1.0, ge=0.1, le=5.0),
):
    """Community detection results (Louvain)."""
    try:
        G = get_graph()
        return detect_communities(G, resolution=resolution)
    except Exception:
        log.exception("Error in get_clusters")
        raise HTTPException(status_code=500, detail="Clustering error")


@router.get("/centrality")
async def get_centrality(
    top_n: int = Query(50, ge=10, le=200),
):
    """Centrality metrics (degree, betweenness, pagerank)."""
    try:
        G = get_graph()
        return compute_centrality(G, top_n=top_n)
    except Exception:
        log.exception("Error in get_centrality")
        raise HTTPException(status_code=500, detail="Centrality error")


@router.get("/metrics")
async def get_metrics():
    """Graph-level statistics."""
    try:
        return graph_stats()
    except Exception:
        log.exception("Error in get_metrics")
        raise HTTPException(status_code=500, detail="Metrics error")
