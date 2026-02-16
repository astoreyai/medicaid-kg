#!/usr/bin/env python3
"""One-shot graph construction script.

Builds the NetworkX knowledge graph from DuckDB aggregations and saves to pickle.
Expected: ~50K nodes, ~500K edges, ~5 min runtime.

Usage:
    python -m scripts.build_graph
"""

import sys
import time
import logging

# Add parent to path for imports
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

from backend.graph.builder import build_graph
from backend.graph.store import save_graph, graph_stats
from backend.graph.community import detect_communities, compute_centrality

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)


def main():
    log.info("=" * 60)
    log.info("HHS Medical Knowledge Graph - Build Script")
    log.info("=" * 60)

    # Build graph
    t0 = time.time()
    G = build_graph()
    build_time = time.time() - t0
    log.info(f"Graph built in {build_time:.1f}s")

    # Save
    save_graph(G)

    # Print stats
    if hasattr(graph_stats, "__wrapped__"):
        graph_stats.__wrapped__(G)
    log.info("\nGraph Statistics:")
    log.info(f"  Total nodes: {G.number_of_nodes():,}")
    log.info(f"  Total edges: {G.number_of_edges():,}")

    # Count by entity type
    entity_counts = {}
    for _, data in G.nodes(data=True):
        et = data.get("entity_type", "unknown")
        entity_counts[et] = entity_counts.get(et, 0) + 1

    log.info("\n  Node counts by type:")
    for et, count in sorted(entity_counts.items(), key=lambda x: -x[1]):
        log.info(f"    {et}: {count:,}")

    # Count by edge type
    edge_counts = {}
    for _, _, data in G.edges(data=True):
        rt = data.get("relation", "unknown")
        edge_counts[rt] = edge_counts.get(rt, 0) + 1

    log.info("\n  Edge counts by type:")
    for rt, count in sorted(edge_counts.items(), key=lambda x: -x[1]):
        log.info(f"    {rt}: {count:,}")

    # Community detection
    log.info("\nRunning community detection...")
    t1 = time.time()
    communities = detect_communities(G)
    log.info(f"  Communities: {communities['num_communities']}")
    log.info(f"  Modularity: {communities['modularity']:.4f}")
    log.info(f"  Time: {time.time() - t1:.1f}s")

    # Centrality (top 10)
    log.info("\nComputing centrality metrics...")
    t2 = time.time()
    centrality = compute_centrality(G, top_n=10)
    log.info("  Top 10 by PageRank:")
    for item in centrality["pagerank"][:10]:
        label = G.nodes[item["node"]].get("label", item["node"])
        log.info(f"    {label}: {item['score']:.6f}")
    log.info(f"  Time: {time.time() - t2:.1f}s")

    log.info(f"\nTotal build time: {time.time() - t0:.1f}s")
    log.info("Done!")


if __name__ == "__main__":
    main()
