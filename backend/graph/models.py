"""Node/edge type enums and data models for the medical knowledge graph."""

from enum import Enum


class MedEntityType(str, Enum):
    PROVIDER = "provider"
    HCPCS = "hcpcs"
    STATE = "state"
    METRO = "metro"
    DOMAIN = "domain"
    DRUG_CLASS = "drug_class"
    CANCER_TYPE = "cancer_type"
    PROVIDER_TYPE = "provider_type"


class MedRelationType(str, Enum):
    BILLS = "bills"  # Provider -> HCPCS
    LOCATED_IN = "located_in"  # Provider -> State
    HAS_TAXONOMY = "has_taxonomy"  # Provider -> ProviderType
    BELONGS_TO = "belongs_to"  # HCPCS -> Domain
    CLASSIFIED_AS = "classified_as"  # HCPCS -> DrugClass
    TREATS = "treats"  # DrugClass -> CancerType
    HAS_TYPOLOGY = "has_typology"  # State -> TypeClass
    IN_METRO = "in_metro"  # Provider -> Metro


# Node color schemes
NODE_COLORS = {
    MedEntityType.PROVIDER: {
        "Oncology": "#B41E1E",
        "Primary Care": "#003366",
        "Behavioral Health": "#6A5ACD",
        "Other": "#808080",
    },
    MedEntityType.HCPCS: "#FF8C00",
    MedEntityType.STATE: {
        "Type 1: Integrated": "#2E8B57",
        "Type 2: Imaging-Focused": "#4682B4",
        "Type 3: Fragmented": "#DAA520",
        "Type 4: PCM-Dominant": "#CD853F",
        "Type 5: Absent/Minimal": "#B41E1E",
    },
    MedEntityType.DOMAIN: "#9B59B6",
    MedEntityType.DRUG_CLASS: {
        "immunotherapy": "#FF6347",
        "targeted": "#20B2AA",
        "chemotherapy": "#4169E1",
        "hormonal": "#DDA0DD",
        "supportive": "#90EE90",
        "biosimilar": "#87CEEB",
    },
    MedEntityType.CANCER_TYPE: "#E74C3C",
    MedEntityType.METRO: "#2C3E50",
    MedEntityType.PROVIDER_TYPE: "#34495E",
}

# Node shapes for React Flow
NODE_SHAPES = {
    MedEntityType.PROVIDER: "rounded_rect",
    MedEntityType.HCPCS: "hexagon",
    MedEntityType.STATE: "square",
    MedEntityType.DOMAIN: "diamond",
    MedEntityType.DRUG_CLASS: "stadium",
    MedEntityType.CANCER_TYPE: "circle",
    MedEntityType.METRO: "rounded_rect",
    MedEntityType.PROVIDER_TYPE: "rounded_rect",
}
