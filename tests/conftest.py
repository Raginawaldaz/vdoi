"""测试共用夹具。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest


@pytest.fixture
def sample_project(tmp_path: Path) -> Path:
    """构造一个最小可校验项目。"""
    project_dir = tmp_path / "demo"
    assets = project_dir / "assets"
    assets.mkdir(parents=True)
    (assets / "fig.png").write_bytes(b"png")
    (project_dir / "project.json").write_text(
        json.dumps(
            {
                "title": "演示教程",
                "outputName": "demo",
                "voice": "zh-CN-XiaoxiaoNeural",
                "rate": "+16%",
                "fps": 30,
                "width": 1920,
                "height": 1080,
                "workers": 2,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    slides = [
        {
            "id": "s01_cover",
            "type": "cover",
            "title": "演示教程",
            "cues": [{"sub": "你好。", "tts": "你好。"}],
        },
        {
            "id": "s02_ui",
            "type": "split_image",
            "title": "界面",
            "image": "fig.png",
            "bullets": ["打开程序"],
            "cues": [{"sub": "打开程序。", "tts": "打开程序。"}],
        },
    ]
    (project_dir / "slides.json").write_text(
        json.dumps(slides, ensure_ascii=False),
        encoding="utf-8",
    )
    return project_dir
