"""幻灯片教程片合成引擎。

对外提供项目校验、配音、预览和渲染能力。
"""

from vdoi.audio import generate_audio
from vdoi.project import init_project, project_status
from vdoi.render import render_full, render_preview
from vdoi.schema import validate_project

__all__ = [
    "generate_audio",
    "init_project",
    "project_status",
    "render_full",
    "render_preview",
    "validate_project",
]
