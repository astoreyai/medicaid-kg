"""Natural language agent using Claude Agent SDK with custom MCP tools.

Uses ClaudeSDKClient for in-process MCP server support (custom tools).
The SDK requires Claude Code CLI (npm install -g @anthropic-ai/claude-code).
"""

import logging
from typing import AsyncGenerator

from claude_agent_sdk import (
    ClaudeSDKClient,
    ClaudeAgentOptions,
    AssistantMessage,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolUseBlock,
    ToolResultBlock,
)

from backend.config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from backend.agents.personas import PERSONAS
from backend.agents.tools import create_medicaid_mcp_server

log = logging.getLogger(__name__)


async def run_agent_query(
    query: str,
    persona: str = "medical_informaticist",
    context: dict | None = None,
) -> AsyncGenerator[dict, None]:
    """Run a Claude Agent SDK query and yield SSE-compatible chunks.

    Yields dicts with keys: type (text|tool_use|tool_result|error|done), content
    """
    persona_config = PERSONAS.get(persona, PERSONAS["medical_informaticist"])

    if not ANTHROPIC_API_KEY:
        yield {"type": "error", "content": "ANTHROPIC_API_KEY not configured"}
        return

    # Create in-process MCP server with Medicaid tools
    mcp_server = create_medicaid_mcp_server()

    options = ClaudeAgentOptions(
        system_prompt=persona_config["system_prompt"],
        model=CLAUDE_MODEL,
        max_turns=5,
        permission_mode="bypassPermissions",
        mcp_servers={"medicaid": mcp_server},
        allowed_tools=[
            "mcp__medicaid__execute_query",
            "mcp__medicaid__graph_search",
            "mcp__medicaid__graph_neighborhood",
        ],
    )

    try:
        async with ClaudeSDKClient(options=options) as client:
            await client.query(query)

            async for msg in client.receive_response():
                # Check MCP server connection status
                if isinstance(msg, SystemMessage) and msg.subtype == "init":
                    mcp_status = msg.data.get("mcp_servers", [])
                    failed = [
                        s for s in mcp_status if s.get("status") != "connected"
                    ]
                    if failed:
                        log.warning(f"MCP servers failed to connect: {failed}")
                    continue

                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            yield {"type": "text", "content": block.text}
                        elif isinstance(block, ToolUseBlock):
                            yield {
                                "type": "tool_use",
                                "content": {
                                    "tool": block.name,
                                    "input": block.input,
                                    "id": block.id,
                                },
                            }
                        elif isinstance(block, ToolResultBlock):
                            yield {
                                "type": "tool_result",
                                "content": {
                                    "tool_use_id": block.tool_use_id,
                                    "result": block.content,
                                },
                            }

                elif isinstance(msg, ResultMessage):
                    cost = msg.total_cost_usd if msg.total_cost_usd else 0
                    yield {
                        "type": "done",
                        "content": {
                            "turns": msg.num_turns,
                            "cost_usd": round(cost, 4),
                            "duration_ms": msg.duration_ms,
                        },
                    }

    except Exception:
        log.exception("Agent SDK error")
        yield {"type": "error", "content": "Agent encountered an internal error"}
