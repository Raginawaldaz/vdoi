"""项目配置加载与默认值封装。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vdoi.core.constants import (
    DEFAULT_FPS,
    DEFAULT_HEIGHT,
    DEFAULT_RATE,
    DEFAULT_VOICE,
    DEFAULT_WIDTH,
    DEFAULT_WORKERS,
    PROJECT_CONFIG_NAME,
    SAMPLE_RATE,
)
from vdoi.core.exceptions import ValidationError
from vdoi.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class ProjectConfig:
    """单部教程片的可复用渲染参数。"""

    title: str
    output_name: str
    voice: str
    rate: str
    fps: int
    width: int
    height: int
    workers: int
    browser_path: str | None
    sample_rate: int


def _require_text(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"project.json 缺少有效字段: {key}")
    return value.strip()


def _optional_text(payload: dict[str, Any], key: str, default: str) -> str:
    value = payload.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"project.json 字段非法: {key}")
    return value.strip()


def _optional_int(payload: dict[str, Any], key: str, default: int) -> int:
    value = payload.get(key, default)
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValidationError(f"project.json 字段必须是正整数: {key}")
    return value


def load_project_config(project_dir: Path) -> ProjectConfig:
    """读取并校验 project.json。

    Args:
        project_dir: 项目目录。

    Returns:
        填充默认值后的项目配置。

    Raises:
        ValidationError: 文件缺失或字段非法。
    """
    config_path = project_dir / PROJECT_CONFIG_NAME
    if not config_path.is_file():
        raise ValidationError(f"未找到 {PROJECT_CONFIG_NAME}: {config_path}")
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        logger.exception("project.json 解析失败 path=%s", config_path)
        raise ValidationError(f"project.json 不是合法 JSON: {config_path}") from exc
    if not isinstance(payload, dict):
        raise ValidationError("project.json 根节点必须是对象")

    fps = _optional_int(payload, "fps", DEFAULT_FPS)
    if SAMPLE_RATE % fps != 0:
        raise ValidationError("fps 必须能整除 48000，以保证帧锁定音轨")

    browser_path = payload.get("browserPath")
    if browser_path is not None and (
        not isinstance(browser_path, str) or not browser_path.strip()
    ):
        raise ValidationError("browserPath 必须是非空字符串")

    return ProjectConfig(
        title=_require_text(payload, "title"),
        output_name=_require_text(payload, "outputName"),
        voice=_optional_text(payload, "voice", DEFAULT_VOICE),
        rate=_optional_text(payload, "rate", DEFAULT_RATE),
        fps=fps,
        width=_optional_int(payload, "width", DEFAULT_WIDTH),
        height=_optional_int(payload, "height", DEFAULT_HEIGHT),
        workers=_optional_int(payload, "workers", DEFAULT_WORKERS),
        browser_path=browser_path.strip() if isinstance(browser_path, str) else None,
        sample_rate=SAMPLE_RATE,
    )
