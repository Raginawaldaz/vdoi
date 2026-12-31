"""stdio MCP 服务，把 VDOI 工作流暴露给 Agent。"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from vdoi.audio import generate_audio, list_voices
from vdoi.core.exceptions import AppError, InfrastructureError
from vdoi.core.paths import resolve_workspace_project
from vdoi.project import init_project, project_status
from vdoi.render import render_full, render_preview
from vdoi.schema import validate_project
from vdoi.utils.logger import get_logger

logger = get_logger(__name__)
mcp = FastMCP("vdoi")


def _ok(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _fail(exc: Exception) -> str:
    if isinstance(exc, AppError):
        logger.error("%s", exc)
    else:
        logger.exception("MCP 工具失败")
    return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)


@mcp.tool()
def vdoi_init_project(project_dir: str, title: str, output_name: str) -> str:
    """在 examples/ 或 projects/ 下创建新的教程片项目。"""
    try:
        path = resolve_workspace_project(project_dir)
        return _ok(init_project(path, title, output_name))
    except (AppError, InfrastructureError) as exc:
        return _fail(exc)


@mcp.tool()
def vdoi_validate(project_dir: str) -> str:
    """校验项目配置、幻灯片字段和截图是否齐全。"""
    try:
        path = resolve_workspace_project(project_dir)
        config, slides = validate_project(path)
        return _ok({"ok": True, "title": config.title, "slides": len(slides)})
    except (AppError, InfrastructureError) as exc:
        return _fail(exc)


@mcp.tool()
async def vdoi_list_voices() -> str:
    """列出可用的 Edge TTS 音色。"""
    try:
        return _ok(await list_voices())
    except (AppError, InfrastructureError) as exc:
        return _fail(exc)


@mcp.tool()
async def vdoi_generate_audio(project_dir: str, reuse_audio: bool = False) -> str:
    """生成或复用旁白，并写出时间轴、主音轨和字幕。"""
    try:
        path = resolve_workspace_project(project_dir)
        summary = await asyncio.to_thread(generate_audio, path, reuse_audio)
        return _ok(summary)
    except (AppError, InfrastructureError) as exc:
        return _fail(exc)


@mcp.tool()
async def vdoi_preview(project_dir: str) -> str:
    """渲染代表页预览图，返回 PNG 路径列表。"""
    try:
        path = resolve_workspace_project(project_dir)
        previews = await asyncio.to_thread(render_preview, path)
        return _ok({"previews": previews})
    except (AppError, InfrastructureError) as exc:
        return _fail(exc)


@mcp.tool()
async def vdoi_render(project_dir: str, workers: int = 4) -> str:
    """渲染完整 MP4 成片。长任务，完成后返回成片路径。"""
    try:
        path = resolve_workspace_project(project_dir)
        result = await asyncio.to_thread(render_full, path, workers)
        return _ok(result)
    except (AppError, InfrastructureError) as exc:
        return _fail(exc)


@mcp.tool()
def vdoi_status(project_dir: str) -> str:
    """报告音轨、时间轴、预览和成片是否齐全。"""
    try:
        path = resolve_workspace_project(project_dir)
        return _ok(project_status(path))
    except (AppError, InfrastructureError) as exc:
        return _fail(exc)


def main() -> None:
    """以 stdio 方式启动 MCP 服务。"""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
