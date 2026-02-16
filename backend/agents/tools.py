"""Agent tools for Medicaid data exploration via Claude Agent SDK.

Uses @tool decorator and create_sdk_mcp_server() to create an in-process
MCP server with three custom tools for querying the dataset and graph.
"""

import logging
from typing import Any

from claude_agent_sdk import tool, create_sdk_mcp_server

from backend.agents.sql_generator import execute_sql
from backend.graph.community import search_nodes
from backend.graph.serializers import neighborhood_to_react_flow
from backend.graph.store import get_graph

log = logging.getLogger(__name__)


@tool(
    "execute_query",
    "Execute a DuckDB SQL query against the Medicaid dataset and return results. "
    "Only SELECT queries allowed. Limited to 1000 rows. "
    "Tables: 'medicaid' (parquet view with columns BILLING_PROVIDER_NPI_NUM, "
    "SERVICING_PROVIDER_NPI_NUM, HCPCS_CODE, CLAIM_FROM_MONTH, "
    "TOTAL_UNIQUE_BENEFICIARIES, TOTAL_CLAIMS, TOTAL_PAID), "
    "'nppes' (provider registry with npi, provider_name, state, city, taxonomy, entity_type).",
    {"sql": str},
)
async def execute_query_tool(args: dict[str, Any]) -> dict[str, Any]:
    """Validate and execute SQL against DuckDB."""
    result = execute_sql(args["sql"])
    if result.get("error"):
        return {
            "content": [{"type": "text", "text": f"Query error: {result['error']}"}],
            "is_error": True,
        }
    summary = (
        f"Returned {result['row_count']} rows, {len(result['columns'])} columns"
        f"{' (truncated)' if result.get('truncated') else ''}.\n"
        f"Columns: {', '.join(result['columns'])}"
    )
    return {
        "content": [
            {
                "type": "text",
                "text": f"{summary}\n\nResults:\n{_format_rows(result['columns'], result['rows'])}",
            }
        ]
    }


@tool(
    "graph_search",
    "Search the knowledge graph for providers, HCPCS codes, states, drug classes, or domains. "
    "Returns node IDs, labels, entity types, and spending totals.",
    {"query": str, "limit": int},
)
async def graph_search_tool(args: dict[str, Any]) -> dict[str, Any]:
    """Full-text search across 550K+ graph nodes."""
    G = get_graph()
    limit = min(max(int(args.get("limit", 10)), 1), 100)
    results = search_nodes(G, args["query"], limit=limit)
    if not results:
        return {
            "content": [{"type": "text", "text": f"No results for '{args['query']}'"}]
        }
    lines = []
    for r in results:
        line = f"- {r['label']} ({r['entity_type']}"
        if r.get("total_paid"):
            line += f", ${r['total_paid']:,.0f}"
        line += f") id={r['node_id']}"
        lines.append(line)
    return {"content": [{"type": "text", "text": "\n".join(lines)}]}


@tool(
    "graph_neighborhood",
    "Get the N-hop neighborhood of a node in the knowledge graph. "
    "Node IDs follow the format: 'provider:1234567890', 'hcpcs:J9271', 'state:TX', etc.",
    {"node_id": str, "depth": int},
)
async def graph_neighborhood_tool(args: dict[str, Any]) -> dict[str, Any]:
    """Retrieve subgraph around a specific node."""
    G = get_graph()
    node_id = args["node_id"]
    if node_id not in G:
        return {
            "content": [
                {"type": "text", "text": f"Node '{node_id}' not found in graph"}
            ],
            "is_error": True,
        }
    depth = min(max(int(args.get("depth", 1)), 1), 4)
    result = neighborhood_to_react_flow(G, node_id, depth=depth)
    nodes_summary = [
        {"id": n["id"], "label": n["data"]["label"], "type": n["data"]["entityType"]}
        for n in result["nodes"][:20]
    ]
    return {
        "content": [
            {
                "type": "text",
                "text": (
                    f"Neighborhood of {node_id}: "
                    f"{result['total_nodes']} nodes, {result['total_edges']} edges.\n"
                    f"Top nodes: {_format_nodes(nodes_summary)}"
                ),
            }
        ]
    }


def _format_rows(columns: list[str], rows: list[dict], max_rows: int = 20) -> str:
    """Format query results as a readable table."""
    if not rows:
        return "(no rows)"
    display = rows[:max_rows]
    lines = [" | ".join(columns)]
    lines.append("-" * len(lines[0]))
    for row in display:
        lines.append(" | ".join(str(row.get(c, "")) for c in columns))
    if len(rows) > max_rows:
        lines.append(f"... and {len(rows) - max_rows} more rows")
    return "\n".join(lines)


def _format_nodes(nodes: list[dict]) -> str:
    """Format node summaries."""
    return ", ".join(f"{n['label']} ({n['type']})" for n in nodes)


def create_medicaid_mcp_server():
    """Create the in-process MCP server with all Medicaid tools."""
    return create_sdk_mcp_server(
        name="medicaid",
        version="1.0.0",
        tools=[execute_query_tool, graph_search_tool, graph_neighborhood_tool],
    )
