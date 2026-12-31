"""更多 schema 与配置失败分支。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from vdoi.core.exceptions import ValidationError
from vdoi.schema import validate_project


def test_validate_project_when_config_missing_raises(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="project.json"):
        validate_project(tmp_path)


def test_validate_project_when_duplicate_id_raises(sample_project: Path) -> None:
    slides = json.loads((sample_project / "slides.json").read_text(encoding="utf-8"))
    slides[1]["id"] = "s01_cover"
    (sample_project / "slides.json").write_text(
        json.dumps(slides, ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="id 重复"):
        validate_project(sample_project)


def test_validate_project_when_toc_items_missing_raises(sample_project: Path) -> None:
    slides = json.loads((sample_project / "slides.json").read_text(encoding="utf-8"))
    slides[0] = {
        "id": "s01_toc",
        "type": "toc",
        "title": "目录",
        "cues": [{"sub": "目录。", "tts": "目录。"}],
    }
    (sample_project / "slides.json").write_text(
        json.dumps(slides, ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="items"):
        validate_project(sample_project)


def test_example_project_when_validated_has_34_slides() -> None:
    from vdoi.core.paths import get_repo_root

    project_dir = get_repo_root() / "examples" / "sensitive-words-tutorial"
    _config, slides = validate_project(project_dir)
    assert len(slides) == 34
