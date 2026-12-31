"""时间轴读取、分段与缺音轨时的渲染保护。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from vdoi.core.exceptions import ValidationError
from vdoi.render import load_timeline, render_full, split_chunks


def test_load_timeline_when_missing_raises(sample_project: Path) -> None:
    with pytest.raises(ValidationError, match="时间轴"):
        load_timeline(sample_project)


def test_split_chunks_when_two_workers_respects_slide_boundary(
    tmp_path: Path,
) -> None:
    timeline = {
        "totalFrames": 100,
        "slides": [
            {"endFrame": 60},
            {"endFrame": 100},
        ],
    }
    job_base = {
        "timeline_json": "{}",
        "images": [],
        "html_uri": "file:///demo.html",
        "browser_path": None,
        "width": 1920,
        "height": 1080,
        "ffmpeg_exe": "ffmpeg",
        "fps": 30,
    }
    chunks = split_chunks(timeline, 2, tmp_path, job_base)
    assert len(chunks) == 2
    assert chunks[0].end_frame == 60
    assert chunks[1].start_frame == 60


def test_render_full_when_wav_missing_raises(sample_project: Path) -> None:
    (sample_project / "timeline.json").write_text(
        json.dumps(
            {"fps": 30, "totalFrames": 10, "totalDurationSec": 0.3, "slides": []}
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="master_audio.wav"):
        render_full(sample_project, workers=1)
