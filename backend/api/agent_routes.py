"""Agent API routes: NL query with persona selection, SSE streaming."""

import asyncio
import json
import logging
import re
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from backend.agents.nl_agent import run_agent_query
from backend.agents.personas import PERSONAS

log = logging.getLogger(__name__)
router = APIRouter()

# Timeout for agent queries (seconds)
AGENT_QUERY_TIMEOUT = 120

VALID_PIPELINES = {"clustering", "trends", "equity", "geographic"}
VALID_PROVIDER_TYPES = {"Oncology", "Primary Care", "Behavioral Health", "Other"}
VALID_METRICS = {"spending", "j9_spending", "survivorship_spending"}
VALID_ENTITY_TYPES = {"state", "provider"}


class AgentQueryRequest(BaseModel):
    query: str
    persona: str = "medical_informaticist"
    context: dict | None = None

    @field_validator("query")
    @classmethod
    def query_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Query cannot be empty")
        if len(v) > 2000:
            raise ValueError("Query too long (max 2000 characters)")
        return v

    @field_validator("persona")
    @classmethod
    def persona_valid(cls, v: str) -> str:
        if v not in PERSONAS:
            raise ValueError(
                f"Invalid persona: {v}. Valid personas: {sorted(PERSONAS.keys())}"
            )
        return v


@router.post("/query")
async def agent_query(request: AgentQueryRequest):
    """NL query with persona selection, returns SSE stream."""

    async def event_stream():
        deadline = asyncio.get_event_loop().time() + AGENT_QUERY_TIMEOUT
        try:
            async for chunk in run_agent_query(
                query=request.query,
                persona=request.persona,
                context=request.context,
            ):
                if asyncio.get_event_loop().time() > deadline:
                    log.warning(f"Agent query timed out: {request.query[:100]}")
                    yield f"data: {json.dumps({'error': 'Query timed out', 'type': 'timeout'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                yield f"data: {json.dumps(chunk)}\n\n"
            yield "data: [DONE]\n\n"
        except asyncio.TimeoutError:
            log.warning(f"Agent query timed out: {request.query[:100]}")
            yield f"data: {json.dumps({'error': 'Query timed out', 'type': 'timeout'})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception:
            log.exception("Agent query error")
            yield f"data: {json.dumps({'error': 'Internal error', 'type': 'internal_error'})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/personas")
async def list_personas():
    """List available agent personas."""
    try:
        return {
            name: {
                "label": p["label"],
                "description": p["description"],
                "temperature": p["temperature"],
                "example_query": p["example_query"],
            }
            for name, p in PERSONAS.items()
        }
    except Exception:
        log.exception("Error listing personas")
        raise HTTPException(status_code=500, detail="Error listing personas")


# --- Pipeline parameter models (validated before passing to runners) ---

class ClusteringParams(BaseModel):
    pca_components: int = Field(10, ge=2, le=50)
    min_cluster_size: int = Field(20, ge=5, le=500)
    min_samples: int = Field(5, ge=1, le=100)


class TrendsParams(BaseModel):
    state: str | None = None
    domain: str | None = None

    @field_validator("state")
    @classmethod
    def state_valid(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^[A-Z]{2}$", v):
            raise ValueError("State must be a 2-letter uppercase code")
        return v


class EquityParams(BaseModel):
    metric: str = "spending"
    entity_type: str = "state"

    @field_validator("metric")
    @classmethod
    def metric_valid(cls, v: str) -> str:
        if v not in VALID_METRICS:
            raise ValueError(f"Invalid metric: {v}. Valid: {sorted(VALID_METRICS)}")
        return v

    @field_validator("entity_type")
    @classmethod
    def entity_type_valid(cls, v: str) -> str:
        if v not in VALID_ENTITY_TYPES:
            raise ValueError(f"Invalid entity_type: {v}. Valid: {sorted(VALID_ENTITY_TYPES)}")
        return v


class GeographicParams(BaseModel):
    provider_type: str = "Oncology"
    min_providers: int = Field(5, ge=1, le=100)

    @field_validator("provider_type")
    @classmethod
    def provider_type_valid(cls, v: str) -> str:
        if v not in VALID_PROVIDER_TYPES:
            raise ValueError(f"Invalid provider_type: {v}. Valid: {sorted(VALID_PROVIDER_TYPES)}")
        return v


PIPELINE_PARAM_MODELS = {
    "clustering": ClusteringParams,
    "trends": TrendsParams,
    "equity": EquityParams,
    "geographic": GeographicParams,
}


class PipelineRequest(BaseModel):
    pipeline: str  # clustering, trends, equity, geographic
    params: dict | None = None

    @field_validator("pipeline")
    @classmethod
    def pipeline_valid(cls, v: str) -> str:
        if v not in VALID_PIPELINES:
            raise ValueError(
                f"Invalid pipeline: {v}. Valid pipelines: {sorted(VALID_PIPELINES)}"
            )
        return v


@router.post("/statistical/{pipeline}")
async def run_pipeline(pipeline: str, request: PipelineRequest):
    """Trigger a statistical pipeline."""
    if pipeline not in VALID_PIPELINES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown pipeline: {pipeline}. Valid pipelines: {sorted(VALID_PIPELINES)}",
        )

    # Validate params against the pipeline-specific model
    param_model = PIPELINE_PARAM_MODELS[pipeline]
    try:
        validated = param_model(**(request.params or {}))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid parameters: {e}")

    try:
        from backend.pipelines import clustering, trends, equity, geographic

        pipelines = {
            "clustering": clustering.run,
            "trends": trends.run,
            "equity": equity.run,
            "geographic": geographic.run,
        }

        runner = pipelines[pipeline]
        result = runner(**validated.model_dump(exclude_none=True))
        return result
    except HTTPException:
        raise
    except Exception:
        log.exception(f"Pipeline '{pipeline}' failed")
        raise HTTPException(status_code=500, detail="Pipeline execution error")
