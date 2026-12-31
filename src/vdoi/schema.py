"""校验 project.json、slides.json 与截图资源是否齐全。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from vdoi.core.config import ProjectConfig, load_project_config
from vdoi.core.constants import (
    ASSETS_DIR_NAME,
    IMAGE_SLIDE_TYPES,
    SLIDE_TYPES,
    SLIDES_NAME,
)
from vdoi.core.exceptions import ValidationError
from vdoi.utils.logger import get_logger

logger = get_logger(__name__)

ZOOM_BOX_KEYS = ("x", "y", "w", "h")
ZOOM_KEYS = ("scale", "originX", "originY", "box")


def load_slides(project_dir: Path) -> list[dict[str, Any]]:
    """读取 slides.json。

    Args:
        project_dir: 项目目录。

    Returns:
        幻灯片对象列表。

    Raises:
        ValidationError: 文件缺失、JSON 非法或根节点不是数组。
    """
    slides_path = project_dir / SLIDES_NAME
    if not slides_path.is_file():
        raise ValidationError(f"未找到 {SLIDES_NAME}: {slides_path}")
    try:
        payload = json.loads(slides_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        logger.exception("slides.json 解析失败 path=%s", slides_path)
        raise ValidationError(f"slides.json 不是合法 JSON: {slides_path}") from exc
    if not isinstance(payload, list) or not payload:
        raise ValidationError("slides.json 必须是非空数组")
    return payload


def validate_project(project_dir: Path) -> tuple[ProjectConfig, list[dict[str, Any]]]:
    """校验项目配置、幻灯片字段和截图文件。

    Args:
        project_dir: 项目目录。

    Returns:
        配置与幻灯片列表。

    Raises:
        ValidationError: 任一校验失败。
    """
    if not project_dir.is_dir():
        raise ValidationError(f"项目目录不存在: {project_dir}")
    config = load_project_config(project_dir)
    slides = load_slides(project_dir)
    seen_ids: set[str] = set()
    for index, slide in enumerate(slides):
        _validate_slide(slide, index, seen_ids, project_dir)
    return config, slides


def _validate_slide(
    slide: Any,
    index: int,
    seen_ids: set[str],
    project_dir: Path,
) -> None:
    if not isinstance(slide, dict):
        raise ValidationError(f"第 {index + 1} 页必须是对象")
    slide_id = slide.get("id")
    if not isinstance(slide_id, str) or not slide_id.strip():
        raise ValidationError(f"第 {index + 1} 页缺少 id")
    if slide_id in seen_ids:
        raise ValidationError(f"幻灯片 id 重复: {slide_id}")
    seen_ids.add(slide_id)

    slide_type = slide.get("type")
    if slide_type not in SLIDE_TYPES:
        raise ValidationError(f"{slide_id} 的 type 非法: {slide_type}")

    _validate_cues(slide_id, slide.get("cues"))
    _validate_type_fields(slide_id, slide_type, slide, project_dir)


def _validate_cues(slide_id: str, cues: Any) -> None:
    if not isinstance(cues, list) or not cues:
        raise ValidationError(f"{slide_id} 的 cues 不能为空")
    for cue_index, cue in enumerate(cues):
        if not isinstance(cue, dict):
            raise ValidationError(f"{slide_id} 第 {cue_index + 1} 条 cue 必须是对象")
        for field in ("sub", "tts"):
            value = cue.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValidationError(
                    f"{slide_id} 第 {cue_index + 1} 条 cue 缺少 {field}"
                )


def _validate_type_fields(
    slide_id: str,
    slide_type: str,
    slide: dict[str, Any],
    project_dir: Path,
) -> None:
    required_text = {
        "cover": ("title",),
        "toc": ("title",),
        "chapter": ("num", "title"),
        "glass_overview": ("title",),
        "key_numbers": ("title",),
        "split_image": ("title", "image"),
        "zoom_focus": ("title", "image"),
        "outro": ("title",),
    }
    for field in required_text[slide_type]:
        value = slide.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"{slide_id} 缺少字段 {field}")

    if slide_type == "toc":
        _require_object_list(slide_id, slide.get("items"), "items")
    if slide_type == "glass_overview":
        _require_object_list(slide_id, slide.get("cards"), "cards")
    if slide_type == "key_numbers":
        _require_object_list(slide_id, slide.get("metrics"), "metrics")
    if slide_type in IMAGE_SLIDE_TYPES:
        _require_object_list(slide_id, slide.get("bullets"), "bullets", as_text=True)
        _validate_image_file(slide_id, slide["image"], project_dir)
    if slide_type == "zoom_focus":
        _validate_zoom(slide_id, slide.get("zoom"))


def _require_object_list(
    slide_id: str,
    value: Any,
    field: str,
    as_text: bool = False,
) -> None:
    if not isinstance(value, list) or not value:
        raise ValidationError(f"{slide_id} 的 {field} 不能为空")
    if as_text:
        for item in value:
            if not isinstance(item, str) or not item.strip():
                raise ValidationError(f"{slide_id} 的 {field} 必须是非空字符串列表")


def _validate_image_file(slide_id: str, image_name: str, project_dir: Path) -> None:
    image_path = project_dir / ASSETS_DIR_NAME / image_name
    if not image_path.is_file():
        raise ValidationError(f"{slide_id} 缺少截图: {image_name}")


def _validate_zoom(slide_id: str, zoom: Any) -> None:
    if not isinstance(zoom, dict):
        raise ValidationError(f"{slide_id} 缺少 zoom 配置")
    for key in ZOOM_KEYS:
        if key not in zoom:
            raise ValidationError(f"{slide_id} 的 zoom 缺少 {key}")
    for key in ("scale", "originX", "originY"):
        value = zoom[key]
        if not isinstance(value, int | float) or isinstance(value, bool):
            raise ValidationError(f"{slide_id} 的 zoom.{key} 必须是数字")
    box = zoom["box"]
    if not isinstance(box, dict):
        raise ValidationError(f"{slide_id} 的 zoom.box 必须是对象")
    for key in ZOOM_BOX_KEYS:
        value = box.get(key)
        if not isinstance(value, int | float) or isinstance(value, bool):
            raise ValidationError(f"{slide_id} 的 zoom.box.{key} 必须是数字")
