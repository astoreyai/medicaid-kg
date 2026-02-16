"""PCA + HDBSCAN provider clustering pipeline."""

import logging
import numpy as np
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
import hdbscan

from backend.graph.store import get_graph
from backend.graph.models import MedEntityType

log = logging.getLogger(__name__)


def run(
    pca_components: int = 10, min_cluster_size: int = 20, min_samples: int = 5
) -> dict:
    """Cluster providers based on their HCPCS billing vectors.

    1. Build provider x HCPCS spending matrix from graph edges
    2. Standardize + PCA
    3. HDBSCAN clustering
    """
    G = get_graph()

    # Collect provider nodes and their billing edges
    providers = []
    hcpcs_set = set()
    provider_spending = {}

    for node_id, data in G.nodes(data=True):
        if data.get("entity_type") != MedEntityType.PROVIDER.value:
            continue
        providers.append(node_id)
        provider_spending[node_id] = {}
        for _, target, edge_data in G.out_edges(node_id, data=True):
            if edge_data.get("relation") == "bills":
                code = target.replace("hcpcs:", "")
                hcpcs_set.add(code)
                provider_spending[node_id][code] = edge_data.get("total_paid", 0)

    if len(providers) < min_cluster_size * 2:
        return {
            "error": "Too few providers for clustering",
            "provider_count": len(providers),
        }

    # Build matrix
    hcpcs_list = sorted(hcpcs_set)
    hcpcs_idx = {code: i for i, code in enumerate(hcpcs_list)}
    X = np.zeros((len(providers), len(hcpcs_list)))

    for i, pid in enumerate(providers):
        for code, amount in provider_spending[pid].items():
            if code in hcpcs_idx:
                X[i, hcpcs_idx[code]] = amount

    # Log-transform (spending is highly skewed)
    X = np.log1p(X)

    # Standardize
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # PCA
    n_components = min(pca_components, X_scaled.shape[1], X_scaled.shape[0])
    pca = PCA(n_components=n_components)
    X_pca = pca.fit_transform(X_scaled)

    # HDBSCAN
    clusterer = hdbscan.HDBSCAN(
        min_cluster_size=min_cluster_size,
        min_samples=min_samples,
        metric="euclidean",
    )
    labels = clusterer.fit_predict(X_pca)

    # Summarize clusters
    cluster_summary = {}
    for i, pid in enumerate(providers):
        label = int(labels[i])
        if label not in cluster_summary:
            cluster_summary[label] = {
                "count": 0,
                "providers": [],
                "total_spending": 0,
            }
        cluster_summary[label]["count"] += 1
        cluster_summary[label]["total_spending"] += G.nodes[pid].get("total_paid", 0)
        if cluster_summary[label]["count"] <= 10:
            cluster_summary[label]["providers"].append(
                {
                    "node_id": pid,
                    "label": G.nodes[pid].get("label", pid),
                    "spending": G.nodes[pid].get("total_paid", 0),
                }
            )

    return {
        "provider_count": len(providers),
        "hcpcs_count": len(hcpcs_list),
        "n_clusters": len(set(labels)) - (1 if -1 in labels else 0),
        "noise_count": int(np.sum(labels == -1)),
        "variance_explained": pca.explained_variance_ratio_.tolist(),
        "total_variance_explained": float(pca.explained_variance_ratio_.sum()),
        "clusters": cluster_summary,
    }
