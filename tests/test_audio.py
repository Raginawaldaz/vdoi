"""字幕对齐与帧锁定音轨测试。"""

from __future__ import annotations

from vdoi.audio import (
    align_cues,
    build_timeline,
    pad_frames_for_type,
    samples_per_frame,
)
from vdoi.core.config import ProjectConfig


def test_samples_per_frame_when_30fps_returns_1600() -> None:
    assert samples_per_frame(48000, 30) == 1600


def test_align_cues_when_word_events_present_matches_text() -> None:
    cues = [
        {"sub": "欢迎使用。", "tts": "欢迎使用。"},
        {"sub": "开始演示。", "tts": "开始演示。"},
    ]
    word_events = [
        {"offset": 0, "duration": 5_000_000, "text": "欢迎"},
        {"offset": 5_000_000, "duration": 5_000_000, "text": "使用"},
        {"offset": 12_000_000, "duration": 5_000_000, "text": "开始"},
        {"offset": 17_000_000, "duration": 5_000_000, "text": "演示"},
    ]
    aligned = align_cues(cues, word_events, 2.4)
    assert aligned[0]["sub"] == "欢迎使用。"
    assert aligned[0]["start"] >= 0
    assert aligned[1]["start"] >= aligned[0]["end"]


def test_align_cues_when_no_word_events_falls_back() -> None:
    cues = [{"sub": "只有一句。", "tts": "只有一句。"}]
    aligned = align_cues(cues, [], 2.0)
    assert len(aligned) == 1
    assert aligned[0]["end"] > aligned[0]["start"]


def test_build_timeline_when_pcm_ready_locks_to_frame() -> None:
    config = ProjectConfig(
        title="演示",
        output_name="demo",
        voice="zh-CN-XiaoxiaoNeural",
        rate="+16%",
        fps=30,
        width=1920,
        height=1080,
        workers=1,
        browser_path=None,
        sample_rate=48000,
    )
    slides = [
        {
            "id": "s01_cover",
            "type": "cover",
            "title": "演示",
            "cues": [{"sub": "你好。", "tts": "你好。"}],
        }
    ]
    pcm = b"\x00\x01" * 1600
    results = [
        {
            "id": "s01_cover",
            "pcm": pcm,
            "n_samples": 1600,
            "audio_sec": 1600 / 48000,
            "cues": [{"sub": "你好。", "start": 0.0, "end": 0.03}],
            "word_count": 1,
        }
    ]
    timeline, master_pcm, subtitles = build_timeline(slides, results, config)
    frame_samples = samples_per_frame(48000, 30)
    pre_frames, post_frames = pad_frames_for_type("cover")
    expected_frames = pre_frames + 1 + post_frames
    assert timeline["totalFrames"] == expected_frames
    assert len(master_pcm) == expected_frames * frame_samples * 2
    assert subtitles[0]["text"] == "你好。"
