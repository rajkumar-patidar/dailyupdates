import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


PROJECT_ROOT = Path(__file__).resolve().parent.parent
AVAILABLE_RESEARCH_TOOLS = {"get_current_datetime", "get_current_weather"}


def call_research_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    """Call an allowlisted tool through the local research MCP server."""
    if tool_name not in AVAILABLE_RESEARCH_TOOLS:
        raise ValueError(f"Unsupported research tool: {tool_name}")
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")
    return asyncio.run(_call_research_tool(tool_name, arguments))


async def _call_research_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "api.research_mcp"],
        cwd=str(PROJECT_ROOT),
    )
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await asyncio.wait_for(session.initialize(), timeout=10)
            result = await asyncio.wait_for(
                session.call_tool(tool_name, arguments),
                timeout=18,
            )

    text_parts = [
        block.text for block in result.content
        if isinstance(getattr(block, "text", None), str)
    ]
    if result.isError:
        return {"error": " ".join(text_parts) or "The research tool failed."}
    if len(text_parts) == 1:
        try:
            return json.loads(text_parts[0])
        except json.JSONDecodeError:
            return {"result": text_parts[0]}
    return {"result": text_parts}