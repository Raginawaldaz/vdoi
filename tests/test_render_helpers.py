"""渲染辅助函数测试。"""

from __future__ import annotations

from pathlib import Path

from vdoi.render import pick_preview_targets, prepare_presentation, unique_images


def test_unique_images_when_repeated_keeps_first_order() -> None:
    timeline = {
        "slides": [
            {"image": "a.png"},
            {"title": "无图"},
            {"image": "a.png"},
            {"image": "b.png"},
        ]
    }
    assert unique_images(timeline) == ["a.png", "b.png"]


def test_pick_preview_targets_when_mixed_types_selects_representatives() -> None:
    timeline = {
        "slides": [
            {"id": "s01", "type": "cover"},
            {"id": "s02", "type": "split_image"},
            {"id": "s03", "type": "split_image"},
            {"id": "s04", "type": "zoom_focus"},
            {"id": "s05", "type": "outro"},
        ]
    }
    targets = pick_preview_targets(timeline)
    ids = [item[0] for item in targets]
    assert ids == ["s01", "s02", "s04", "s05"]


def test_prepare_presentation_when_template_exists_writes_title(
    sample_project: Path,
) -> None:
    html_path = prepare_presentation(sample_project, "演示教程")
    text = html_path.read_text(encoding="utf-8")
    assert html_path.name == "presentation.html"
    assert "<title>演示教程</title>" in text
    assert "TOOLGOOD.WORDS" not in text
    assert "敏感词检测使用教程" not in text
    assert "slide.tag || (TIMELINE && TIMELINE.title)" in text
