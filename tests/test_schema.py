"""项目与幻灯片校验测试。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from vdoi.core.exceptions import ValidationError
from vdoi.schema import validate_project


def test_validate_project_when_complete_returns_slides(sample_project: Path) -> None:
    config, slides = validate_project(sample_project)
    assert config.title == "演示教程"
    assert len(slides) == 2


def test_validate_project_when_image_missing_raises(sample_project: Path) -> None:
    (sample_project / "assets" / "fig.png").unlink()
    with pytest.raises(ValidationError, match="缺少截图"):
        validate_project(sample_project)


def test_validate_project_when_type_unknown_raises(sample_project: Path) -> None:
    slides = json.loads((sample_project / "slides.json").read_text(encoding="utf-8"))
    slides[0]["type"] = "unknown"
    (sample_project / "slides.json").write_text(
        json.dumps(slides, ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="type 非法"):
        validate_project(sample_project)


def test_validate_project_when_cues_empty_raises(sample_project: Path) -> None:
    slides = json.loads((sample_project / "slides.json").read_text(encoding="utf-8"))
    slides[0]["cues"] = []
    (sample_project / "slides.json").write_text(
        json.dumps(slides, ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="cues 不能为空"):
        validate_project(sample_project)


def test_validate_project_when_zoom_invalid_raises(sample_project: Path) -> None:
    slides = json.loads((sample_project / "slides.json").read_text(encoding="utf-8"))
    slides[1]["type"] = "zoom_focus"
    slides[1]["zoom"] = {"scale": 1.2}
    (sample_project / "slides.json").write_text(
        json.dumps(slides, ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="zoom"):
        validate_project(sample_project)
