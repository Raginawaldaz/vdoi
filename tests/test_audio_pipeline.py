"""配音流水线在 mock 外部依赖时的测试。"""

from __future__ import annotations

import json
from pathlib import Path

from vdoi.audio import fmt_srt_time, generate_audio, write_master_wav, write_srt


def test_fmt_srt_time_when_one_second_formats_millis() -> None:
    assert fmt_srt_time(1.234) == "00:00:01,234"


def test_write_srt_when_two_cues_writes_indexes(tmp_path: Path) -> None:
    srt_path = tmp_path / "demo.srt"
    write_srt(
        srt_path,
        [
            {"text": "第一句", "start": 0.1, "end": 1.2},
            {"text": "第二句", "start": 1.2, "end": 2.0},
        ],
    )
    text = srt_path.read_text(encoding="utf-8")
    assert "第一句" in text
    assert "2\n" in text


def test_write_master_wav_when_pcm_given_creates_file(tmp_path: Path) -> None:
    wav_path = tmp_path / "master.wav"
    write_master_wav(wav_path, b"\x00\x00" * 1600, 48000)
    assert wav_path.is_file()
    assert wav_path.stat().st_size > 44


def test_generate_audio_when_reuse_writes_timeline(
    sample_project: Path,
    monkeypatch,
) -> None:
    audio_dir = sample_project / "audio"
    audio_dir.mkdir()
    for slide_id in ("s01_cover", "s02_ui"):
        (audio_dir / f"{slide_id}.mp3").write_bytes(b"fake-mp3")
        (audio_dir / f"{slide_id}.words.json").write_text("[]", encoding="utf-8")

    monkeypatch.setattr(
        "vdoi.audio.decode_mp3_to_pcm",
        lambda _path, _sample_rate: b"\x00\x00" * 1600,
    )
    summary = generate_audio(sample_project, reuse=True)
    assert summary["slides"] == 2
    assert (sample_project / "timeline.json").is_file()
    assert (sample_project / "master_audio.wav").is_file()
    timeline = json.loads(
        (sample_project / "timeline.json").read_text(encoding="utf-8")
    )
    assert timeline["totalFrames"] > 0
