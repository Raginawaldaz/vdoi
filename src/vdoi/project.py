"""创建项目脚手架并汇总项目产物状态。"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from vdoi.core.constants import (
    ASSETS_DIR_NAME,
    AUDIO_DIR_NAME,
    DEFAULT_FPS,
    DEFAULT_HEIGHT,
    DEFAULT_RATE,
    DEFAULT_VOICE,
    DEFAULT_WIDTH,
    DEFAULT_WORKERS,
    MASTER_WAV_NAME,
    OUTPUT_DIR_NAME,
    PREVIEW_DIR_NAME,
    PROJECT_CONFIG_NAME,
    SLIDES_NAME,
    TIMELINE_NAME,
)
from vdoi.core.exceptions import ValidationError
from vdoi.core.paths import get_repo_root
from vdoi.schema import validate_project
from vdoi.utils.logger import get_logger

logger = get_logger(__name__)


def init_project(project_dir: Path, title: str, output_name: str) -> dict[str, str]:
    """创建空项目目录并写入默认配置。

    Args:
        project_dir: 目标项目目录。
        title: 成片标题。
        output_name: 输出文件主名，不含扩展名。

    Returns:
        新建项目的关键路径。

    Raises:
        ValidationError: 目录已存在且非空，或标题非法。
    """
    if not title.strip() or not output_name.strip():
        raise ValidationError("title 与 outputName 不能为空")
    if project_dir.exists() and any(project_dir.iterdir()):
        raise ValidationError(f"项目目录已存在且非空: {project_dir}")

    template_dir = get_repo_root() / "templates" / "project"
    project_dir.mkdir(parents=True, exist_ok=True)
    for folder in (ASSETS_DIR_NAME, AUDIO_DIR_NAME, PREVIEW_DIR_NAME, OUTPUT_DIR_NAME):
        (project_dir / folder).mkdir(exist_ok=True)

    config = {
        "title": title.strip(),
        "outputName": output_name.strip(),
        "voice": DEFAULT_VOICE,
        "rate": DEFAULT_RATE,
        "fps": DEFAULT_FPS,
        "width": DEFAULT_WIDTH,
        "height": DEFAULT_HEIGHT,
        "workers": DEFAULT_WORKERS,
    }
    (project_dir / PROJECT_CONFIG_NAME).write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    slides_template = template_dir / SLIDES_NAME
    if slides_template.is_file():
        shutil.copyfile(slides_template, project_dir / SLIDES_NAME)
    else:
        raise ValidationError(f"缺少项目模板: {slides_template}")

    logger.info("已创建项目 path=%s", project_dir)
    return {
        "projectDir": str(project_dir),
        "projectJson": str(project_dir / PROJECT_CONFIG_NAME),
        "slidesJson": str(project_dir / SLIDES_NAME),
    }


def project_status(project_dir: Path) -> dict[str, Any]:
    """报告音轨、时间轴、预览和成片是否齐全。"""
    config, slides = validate_project(project_dir)
    audio_dir = project_dir / AUDIO_DIR_NAME
    preview_dir = project_dir / PREVIEW_DIR_NAME
    output_dir = project_dir / OUTPUT_DIR_NAME
    missing_audio = [
        slide["id"]
        for slide in slides
        if not (audio_dir / f"{slide['id']}.mp3").is_file()
        or not (audio_dir / f"{slide['id']}.words.json").is_file()
    ]
    preview_files = sorted(preview_dir.glob("*.png")) if preview_dir.is_dir() else []
    mp4_path = output_dir / f"{config.output_name}.mp4"
    srt_path = output_dir / f"{config.output_name}.srt"
    return {
        "projectDir": str(project_dir),
        "title": config.title,
        "slides": len(slides),
        "audioReady": not missing_audio,
        "missingAudio": missing_audio,
        "timelineReady": (project_dir / TIMELINE_NAME).is_file(),
        "masterWavReady": (project_dir / MASTER_WAV_NAME).is_file(),
        "previewCount": len(preview_files),
        "mp4Ready": mp4_path.is_file(),
        "srtReady": srt_path.is_file(),
        "mp4Path": str(mp4_path) if mp4_path.is_file() else "",
        "srtPath": str(srt_path) if srt_path.is_file() else "",
    }
