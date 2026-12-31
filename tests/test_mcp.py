"""MCP 工具注册测试。"""

from __future__ import annotations

import asyncio

from vdoi.mcp_server import mcp

EXPECTED_TOOLS = {
    "vdoi_init_project",
    "vdoi_validate",
    "vdoi_list_voices",
    "vdoi_generate_audio",
    "vdoi_preview",
    "vdoi_render",
    "vdoi_status",
}


def test_mcp_list_tools_when_started_exposes_workflow_tools() -> None:
    tools = asyncio.run(mcp.list_tools())
    names = {tool.name for tool in tools}
    assert EXPECTED_TOOLS <= names
