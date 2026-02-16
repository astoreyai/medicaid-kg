"""Build NetworkX graph from DuckDB aggregations."""

import logging
import networkx as nx

from backend.data.connection import get_connection
from backend.data.aggregations import (
    provider_nodes_query,
    hcpcs_nodes_query,
    provider_hcpcs_edges_query,
    state_summary_query,
)
from backend.data.taxonomies import (
    DOMAINS,
    HCPCS_TO_DOMAIN,
    DRUG_CLASS,
    DRUG_NAMES,
    DRUG_CANCER_TYPE,
    STATE_TYPOLOGY,
    classify_drug,
)
from backend.graph.models import MedEntityType, MedRelationType
from backend.config import MIN_PROVIDER_SPENDING, MIN_HCPCS_CLAIMS

log = logging.getLogger(__name__)


def build_graph() -> nx.DiGraph:
    """Build the full medical knowledge graph from DuckDB aggregations.

    Returns a NetworkX DiGraph with ~50K nodes and ~500K edges.
    """
    G = nx.DiGraph()
    con = get_connection()

    # --- Static taxonomy nodes ---
    _add_domain_nodes(G)
    _add_drug_class_nodes(G)
    _add_cancer_type_nodes(G)
    _add_provider_type_nodes(G)

    # --- Data-driven nodes ---
    _add_state_nodes(G, con)
    _add_hcpcs_nodes(G, con)
    _add_provider_nodes(G, con)

    # --- Edges ---
    _add_provider_hcpcs_edges(G, con)
    _add_classification_edges(G)

    con.close()

    log.info(f"Graph built: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    return G


def _add_domain_nodes(G: nx.DiGraph):
    """Add 12 survivorship domain nodes."""
    for domain_name, codes in DOMAINS.items():
        node_id = f"domain:{domain_name}"
        G.add_node(
            node_id,
            entity_type=MedEntityType.DOMAIN.value,
            label=domain_name.replace("_", " "),
            code_count=len(codes),
        )
    log.info(f"Added {len(DOMAINS)} domain nodes")


def _add_drug_class_nodes(G: nx.DiGraph):
    """Add 6 drug therapy class nodes."""
    for cls_name, codes in DRUG_CLASS.items():
        node_id = f"drug_class:{cls_name}"
        G.add_node(
            node_id,
            entity_type=MedEntityType.DRUG_CLASS.value,
            label=cls_name.replace("_", " ").title(),
            drug_count=len(codes),
        )
    log.info(f"Added {len(DRUG_CLASS)} drug class nodes")


def _add_cancer_type_nodes(G: nx.DiGraph):
    """Add cancer type nodes from drug-cancer associations."""
    cancer_types = set()
    for codes in DRUG_CANCER_TYPE.values():
        cancer_types.update(codes)
    for ct in sorted(cancer_types):
        node_id = f"cancer:{ct}"
        G.add_node(
            node_id,
            entity_type=MedEntityType.CANCER_TYPE.value,
            label=ct.replace("_", " ").title(),
        )
    # Add drug_class -> treats -> cancer_type edges
    for drug_code, cancer_list in DRUG_CANCER_TYPE.items():
        drug_cls = classify_drug(drug_code)
        if drug_cls:
            for ct in cancer_list:
                src = f"drug_class:{drug_cls}"
                tgt = f"cancer:{ct}"
                if not G.has_edge(src, tgt):
                    G.add_edge(
                        src,
                        tgt,
                        relation=MedRelationType.TREATS.value,
                    )
    log.info(f"Added {len(cancer_types)} cancer type nodes")


def _add_provider_type_nodes(G: nx.DiGraph):
    """Add 4 provider type classification nodes."""
    for pt in ["Oncology", "Primary Care", "Behavioral Health", "Other"]:
        node_id = f"ptype:{pt}"
        G.add_node(
            node_id,
            entity_type=MedEntityType.PROVIDER_TYPE.value,
            label=pt,
        )
    log.info("Added 4 provider type nodes")


def _add_state_nodes(G: nx.DiGraph, con):
    """Add state nodes with spending aggregations and P3 typology."""
    rows = con.execute(state_summary_query()).fetchall()
    cols = [
        "state",
        "provider_count",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
        "unique_codes",
        "j9_spending",
        "survivorship_spending",
    ]

    for row in rows:
        data = dict(zip(cols, row))
        st = data["state"]
        if not st or len(st) != 2:
            continue

        typology = STATE_TYPOLOGY.get(st, {})
        node_id = f"state:{st}"
        G.add_node(
            node_id,
            entity_type=MedEntityType.STATE.value,
            label=st,
            provider_count=data["provider_count"],
            total_paid=float(data["total_paid"] or 0),
            total_claims=int(data["total_claims"] or 0),
            total_beneficiaries=int(data["total_beneficiaries"] or 0),
            j9_spending=float(data["j9_spending"] or 0),
            survivorship_spending=float(data["survivorship_spending"] or 0),
            model_type=typology.get("model_type", "Unknown"),
            expansion_status=typology.get("expansion_status", "Unknown"),
            composite_score=typology.get("composite_score", 0.0),
            rank=typology.get("rank", 99),
        )

    log.info(
        f"Added {len([n for n in G.nodes if G.nodes[n].get('entity_type') == 'state'])} state nodes"
    )


def _add_hcpcs_nodes(G: nx.DiGraph, con):
    """Add HCPCS code nodes with spending and classification."""
    rows = con.execute(hcpcs_nodes_query(MIN_HCPCS_CLAIMS)).fetchall()
    cols = [
        "code",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
        "provider_count",
        "is_j9",
    ]

    count = 0
    for row in rows:
        data = dict(zip(cols, row))
        code = data["code"]
        if not code:
            continue

        domain = HCPCS_TO_DOMAIN.get(code)
        drug_cls = classify_drug(code)
        drug_name = DRUG_NAMES.get(code)

        node_id = f"hcpcs:{code}"
        G.add_node(
            node_id,
            entity_type=MedEntityType.HCPCS.value,
            label=drug_name or code,
            code=code,
            total_paid=float(data["total_paid"] or 0),
            total_claims=int(data["total_claims"] or 0),
            provider_count=data["provider_count"],
            is_j9=bool(data["is_j9"]),
            domain=domain,
            drug_class=drug_cls,
            drug_name=drug_name,
        )
        count += 1

    log.info(f"Added {count} HCPCS nodes")


def _add_provider_nodes(G: nx.DiGraph, con):
    """Add provider nodes with spending and taxonomy."""
    rows = con.execute(provider_nodes_query(MIN_PROVIDER_SPENDING)).fetchall()
    cols = [
        "npi",
        "provider_name",
        "state",
        "city",
        "zip_code",
        "taxonomy",
        "provider_type",
        "entity_class",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
        "unique_codes",
    ]

    count = 0
    for row in rows:
        data = dict(zip(cols, row))
        npi = data["npi"]
        if not npi:
            continue

        node_id = f"provider:{npi}"
        state = data["state"]
        provider_type = data["provider_type"] or "Other"

        entity_class = data.get("entity_class") or "Unknown"

        G.add_node(
            node_id,
            entity_type=MedEntityType.PROVIDER.value,
            label=data["provider_name"] or npi,
            npi=npi,
            state=state,
            city=data["city"],
            zip_code=data["zip_code"],
            taxonomy=data["taxonomy"],
            provider_type=provider_type,
            entity_class=entity_class,
            total_paid=float(data["total_paid"] or 0),
            total_claims=int(data["total_claims"] or 0),
            total_beneficiaries=int(data["total_beneficiaries"] or 0),
            unique_codes=data["unique_codes"],
        )

        # Provider -> State edge
        if state and len(state) == 2:
            state_id = f"state:{state}"
            if state_id in G:
                G.add_edge(
                    node_id,
                    state_id,
                    relation=MedRelationType.LOCATED_IN.value,
                )

        # Provider -> ProviderType edge
        ptype_id = f"ptype:{provider_type}"
        if ptype_id in G:
            G.add_edge(
                node_id,
                ptype_id,
                relation=MedRelationType.HAS_TAXONOMY.value,
            )

        count += 1

    log.info(f"Added {count} provider nodes")


def _add_provider_hcpcs_edges(G: nx.DiGraph, con):
    """Add Provider -> bills -> HCPCS edges."""
    rows = con.execute(provider_hcpcs_edges_query(MIN_PROVIDER_SPENDING)).fetchall()
    cols = [
        "provider_npi",
        "hcpcs_code",
        "total_paid",
        "total_claims",
        "total_beneficiaries",
    ]

    count = 0
    for row in rows:
        data = dict(zip(cols, row))
        src = f"provider:{data['provider_npi']}"
        tgt = f"hcpcs:{data['hcpcs_code']}"

        if src in G and tgt in G:
            G.add_edge(
                src,
                tgt,
                relation=MedRelationType.BILLS.value,
                total_paid=float(data["total_paid"] or 0),
                total_claims=int(data["total_claims"] or 0),
                total_beneficiaries=int(data["total_beneficiaries"] or 0),
            )
            count += 1

    log.info(f"Added {count} billing edges")


def _add_classification_edges(G: nx.DiGraph):
    """Add HCPCS -> Domain and HCPCS -> DrugClass edges."""
    domain_count = 0
    drug_count = 0

    for node_id, data in G.nodes(data=True):
        if data.get("entity_type") != MedEntityType.HCPCS.value:
            continue

        # HCPCS -> Domain
        domain = data.get("domain")
        if domain:
            domain_id = f"domain:{domain}"
            if domain_id in G:
                G.add_edge(
                    node_id,
                    domain_id,
                    relation=MedRelationType.BELONGS_TO.value,
                )
                domain_count += 1

        # HCPCS -> DrugClass
        drug_cls = data.get("drug_class")
        if drug_cls:
            cls_id = f"drug_class:{drug_cls}"
            if cls_id in G:
                G.add_edge(
                    node_id,
                    cls_id,
                    relation=MedRelationType.CLASSIFIED_AS.value,
                )
                drug_count += 1

    log.info(f"Added {domain_count} domain edges, {drug_count} drug class edges")
