"""按页合成旁白、对齐字幕，并写出帧锁定音轨与时间轴。"""

from __future__ import annotations

import asyncio
import json
import math
import re
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import edge_tts
import imageio_ffmpeg

from vdoi.core.config import ProjectConfig
from vdoi.core.constants import (
    AUDIO_DIR_NAME,
    COVER_OUTRO_TYPES,
    COVER_TOC_TYPES,
    FFMPEG_TIMEOUT_SEC,
    MASTER_WAV_NAME,
    OUTPUT_DIR_NAME,
    PCM_SAMPLE_WIDTH_BYTES,
    POST_FRAMES_COVER_OUTRO,
    POST_FRAMES_DEFAULT,
    POST_FRAMES_TOC_CHAPTER,
    PRE_FRAMES_COVER_TOC,
    PRE_FRAMES_DEFAULT,
    TIMELINE_NAME,
    TOC_CHAPTER_TYPES,
    TTS_CONCURRENCY,
    TTS_TIMEOUT_SEC,
    WORD_BOUNDARY_TICKS,
)
from vdoi.core.exceptions import AudioSynthesisError, MediaDecodeError, ValidationError
from vdoi.schema import validate_project
from vdoi.utils.logger import get_logger

logger = get_logger(__name__)

PUNCT_RE = re.compile(r"[\s，。！？、；：“”‘’「」『』（）()【】\[\]{}.·…—\-+,:;!?/\\]+")
MIN_CUE_SEC = 0.35
CUE_GAP_MERGE_SEC = 0.65
FINAL_CUE_EXTEND_SEC = 0.18
FINAL_CUE_TAIL_SEC = 0.2
SLIDE_CUE_END_PAD_SEC = 0.12


@dataclass(frozen=True)
class SynthContext:
    """单页配音所需的共享上下文。"""

    semaphore: asyncio.Semaphore
    config: ProjectConfig
    audio_dir: Path
    reuse: bool


def clean_text(text: str) -> str:
    """去掉标点与空白，便于字幕与词边界对齐。"""
    return PUNCT_RE.sub("", text).lower()


def samples_per_frame(sample_rate: int, fps: int) -> int:
    """计算每帧采样点数；无法整除时视为配置错误。"""
    if fps <= 0 or sample_rate % fps != 0:
        raise ValidationError("采样率必须能被 fps 整除")
    return sample_rate // fps


def pad_frames_for_type(slide_type: str) -> tuple[int, int]:
    """返回该页类型的前垫/后垫帧数。"""
    pre_frames = (
        PRE_FRAMES_COVER_TOC if slide_type in COVER_TOC_TYPES else PRE_FRAMES_DEFAULT
    )
    if slide_type in COVER_OUTRO_TYPES:
        post_frames = POST_FRAMES_COVER_OUTRO
    elif slide_type in TOC_CHAPTER_TYPES:
        post_frames = POST_FRAMES_TOC_CHAPTER
    else:
        post_frames = POST_FRAMES_DEFAULT
    return pre_frames, post_frames


def decode_mp3_to_pcm(mp3_path: Path, sample_rate: int) -> bytes:
    """把 MP3 解码为单声道 16-bit PCM。"""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(mp3_path),
        "-f",
        "s16le",
        "-acodec",
        "pcm_s16le",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "pipe:1",
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            check=True,
            timeout=FFMPEG_TIMEOUT_SEC,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        logger.exception("MP3 解码失败 path=%s", mp3_path)
        raise MediaDecodeError(f"无法解码音频: {mp3_path}") from exc
    return result.stdout


def build_char_times(
    word_events: list[dict[str, Any]],
) -> list[tuple[str, float, float]]:
    """把词级时间戳展开成字符时间轴。"""
    char_times: list[tuple[str, float, float]] = []
    for event in word_events:
        cleaned = clean_text(str(event.get("text", "")))
        if not cleaned:
            continue
        start_sec = float(event["offset"]) / WORD_BOUNDARY_TICKS
        end_sec = (
            float(event["offset"]) + float(event["duration"])
        ) / WORD_BOUNDARY_TICKS
        char_count = len(cleaned)
        for index, char in enumerate(cleaned):
            char_start = start_sec + (end_sec - start_sec) * (index / char_count)
            char_end = start_sec + (end_sec - start_sec) * ((index + 1) / char_count)
            char_times.append((char, char_start, char_end))
    return char_times


def _fallback_align(
    cues: list[dict[str, Any]],
    total_audio_sec: float,
) -> list[dict[str, Any]]:
    weights = [max(1, len(clean_text(str(cue["tts"])))) for cue in cues]
    total_weight = sum(weights)
    cursor = 0.05
    aligned: list[dict[str, Any]] = []
    available = max(0.2, total_audio_sec - 0.1)
    for cue, weight in zip(cues, weights, strict=True):
        duration = available * (weight / total_weight)
        aligned.append({"sub": cue["sub"], "start": cursor, "end": cursor + duration})
        cursor += duration
    return aligned


def _match_cue_indices(target: str, stream_str: str, cursor: int) -> list[int]:
    matched: list[int] = []
    target_index = 0
    stream_index = cursor
    while target_index < len(target) and stream_index < len(stream_str):
        if stream_str[stream_index] == target[target_index]:
            matched.append(stream_index)
            target_index += 1
            stream_index += 1
            continue
        found = stream_str.find(
            target[target_index],
            stream_index,
            min(len(stream_str), stream_index + 8),
        )
        if found != -1:
            stream_index = found
            matched.append(stream_index)
            target_index += 1
            stream_index += 1
        else:
            target_index += 1
    return matched


def _smooth_cue_gaps(aligned: list[dict[str, Any]], total_audio_sec: float) -> None:
    for index in range(len(aligned) - 1):
        next_start = aligned[index + 1]["start"]
        current_end = aligned[index]["end"]
        if next_start > current_end and next_start - current_end < CUE_GAP_MERGE_SEC:
            aligned[index]["end"] = next_start
        elif next_start < current_end:
            aligned[index]["end"] = next_start
    if aligned:
        aligned[-1]["end"] = min(
            total_audio_sec + FINAL_CUE_TAIL_SEC,
            aligned[-1]["end"] + FINAL_CUE_EXTEND_SEC,
        )


def align_cues(
    cues: list[dict[str, Any]],
    word_events: list[dict[str, Any]],
    total_audio_sec: float,
) -> list[dict[str, Any]]:
    """按词边界把字幕 cue 对齐到真实开口时刻。"""
    if not cues:
        return []
    char_times = build_char_times(word_events)
    if not char_times:
        return _fallback_align(cues, total_audio_sec)

    stream_str = "".join(item[0] for item in char_times)
    aligned: list[dict[str, Any]] = []
    cursor = 0
    for cue in cues:
        target = clean_text(str(cue["tts"]))
        if not target:
            continue
        matched = _match_cue_indices(target, stream_str, cursor)
        if matched:
            start_index = matched[0]
            end_index = matched[-1]
            cursor = end_index + 1
            start_sec = char_times[start_index][1]
            end_sec = char_times[end_index][2]
        else:
            start_sec = aligned[-1]["end"] if aligned else char_times[0][1]
            end_sec = min(total_audio_sec, start_sec + 1.5)
        aligned.append(
            {
                "sub": cue["sub"],
                "start": max(0.0, start_sec),
                "end": min(total_audio_sec, max(start_sec + MIN_CUE_SEC, end_sec)),
            }
        )
    _smooth_cue_gaps(aligned, total_audio_sec)
    return aligned


async def _stream_tts(
    text: str,
    voice: str,
    rate: str,
) -> tuple[bytes, list[dict[str, Any]]]:
    communicate = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    audio_chunks = bytearray()
    word_events: list[dict[str, Any]] = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            word_events.append(
                {
                    "offset": chunk["offset"],
                    "duration": chunk["duration"],
                    "text": chunk["text"],
                }
            )
    return bytes(audio_chunks), word_events


async def synthesize_slide(
    slide: dict[str, Any],
    context: SynthContext,
) -> dict[str, Any]:
    """合成或复用单页旁白，并返回 PCM 与对齐字幕。"""
    slide_id = str(slide["id"])
    mp3_path = context.audio_dir / f"{slide_id}.mp3"
    meta_path = context.audio_dir / f"{slide_id}.words.json"
    full_tts = "".join(str(cue["tts"]) for cue in slide["cues"])

    if context.reuse and mp3_path.exists() and meta_path.exists():
        word_events = json.loads(meta_path.read_text(encoding="utf-8"))
    else:
        async with context.semaphore:
            try:
                audio_bytes, word_events = await asyncio.wait_for(
                    _stream_tts(full_tts, context.config.voice, context.config.rate),
                    timeout=TTS_TIMEOUT_SEC,
                )
            except (
                asyncio.TimeoutError,
                OSError,
                edge_tts.exceptions.EdgeTTSException,
            ) as exc:
                logger.exception("TTS 失败 slide=%s", slide_id)
                raise AudioSynthesisError(f"配音失败: {slide_id}") from exc
        mp3_path.write_bytes(audio_bytes)
        meta_path.write_text(
            json.dumps(word_events, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    pcm = decode_mp3_to_pcm(mp3_path, context.config.sample_rate)
    sample_count = len(pcm) // PCM_SAMPLE_WIDTH_BYTES
    audio_sec = sample_count / context.config.sample_rate
    return {
        "id": slide_id,
        "pcm": pcm,
        "n_samples": sample_count,
        "audio_sec": audio_sec,
        "cues": align_cues(slide["cues"], word_events, audio_sec),
        "word_count": len(word_events),
    }


def fmt_srt_time(seconds: float) -> str:
    """把秒格式化为 SRT 时间戳。"""
    millis = max(0, int(round(seconds * 1000)))
    hours = millis // 3_600_000
    minutes = (millis % 3_600_000) // 60_000
    secs = (millis % 60_000) // 1000
    remain = millis % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{remain:03d}"


def _append_slide_audio(
    master_pcm: bytearray,
    result: dict[str, Any],
    pad: tuple[int, int, int],
) -> None:
    pre_frames, total_frames, frame_samples = pad
    sample_count = int(result["n_samples"])
    pre_samples = pre_frames * frame_samples
    total_samples = total_frames * frame_samples
    tail_samples = total_samples - pre_samples - sample_count
    silence = b"\x00" * PCM_SAMPLE_WIDTH_BYTES
    master_pcm.extend(silence * pre_samples)
    master_pcm.extend(result["pcm"])
    master_pcm.extend(silence * tail_samples)


def build_timeline(
    slides: list[dict[str, Any]],
    results: list[dict[str, Any]],
    config: ProjectConfig,
) -> tuple[dict[str, Any], bytearray, list[dict[str, Any]]]:
    """根据配音结果生成帧锁定时间轴和整片 PCM。"""
    frame_samples = samples_per_frame(config.sample_rate, config.fps)
    master_pcm = bytearray()
    timeline_slides: list[dict[str, Any]] = []
    all_subtitles: list[dict[str, Any]] = []
    current_frame = 0

    for slide, result in zip(slides, results, strict=True):
        pre_frames, post_frames = pad_frames_for_type(str(slide["type"]))
        speech_frames = math.ceil(result["n_samples"] / frame_samples)
        total_frames = pre_frames + speech_frames + post_frames
        _append_slide_audio(
            master_pcm,
            result,
            (pre_frames, total_frames, frame_samples),
        )
        slide_start_sec = current_frame / config.fps
        speech_start_sec = (current_frame + pre_frames) / config.fps
        slide_end_sec = (current_frame + total_frames) / config.fps
        slide_cues = _globalize_cues(
            result["cues"],
            speech_start_sec,
            slide_end_sec,
        )
        all_subtitles.extend(slide_cues)
        slide_entry = {key: value for key, value in slide.items() if key != "cues"}
        slide_entry.update(
            {
                "startFrame": current_frame,
                "endFrame": current_frame + total_frames,
                "totalFrames": total_frames,
                "startSec": round(slide_start_sec, 4),
                "endSec": round(slide_end_sec, 4),
                "durationSec": round(total_frames / config.fps, 4),
                "speechStartSec": round(speech_start_sec, 4),
                "cues": slide_cues,
            }
        )
        timeline_slides.append(slide_entry)
        current_frame += total_frames

    timeline = {
        "title": config.title,
        "fps": config.fps,
        "width": config.width,
        "height": config.height,
        "totalFrames": current_frame,
        "totalDurationSec": round(current_frame / config.fps, 4),
        "slides": timeline_slides,
        "subtitles": all_subtitles,
    }
    return timeline, master_pcm, all_subtitles


def _globalize_cues(
    cues: list[dict[str, Any]],
    speech_start_sec: float,
    slide_end_sec: float,
) -> list[dict[str, Any]]:
    global_cues: list[dict[str, Any]] = []
    for cue in cues:
        start_sec = speech_start_sec + float(cue["start"])
        end_sec = min(
            slide_end_sec - SLIDE_CUE_END_PAD_SEC, speech_start_sec + float(cue["end"])
        )
        if end_sec <= start_sec:
            end_sec = start_sec + MIN_CUE_SEC
        global_cues.append(
            {
                "text": cue["sub"],
                "start": round(start_sec, 3),
                "end": round(end_sec, 3),
            }
        )
    return global_cues


def write_master_wav(wav_path: Path, pcm: bytes, sample_rate: int) -> None:
    """写出整片单声道 WAV。"""
    with wave.open(str(wav_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(PCM_SAMPLE_WIDTH_BYTES)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm)


def write_srt(srt_path: Path, subtitles: list[dict[str, Any]]) -> None:
    """写出外挂 SRT 字幕。"""
    lines: list[str] = []
    for index, subtitle in enumerate(subtitles, 1):
        lines.append(str(index))
        lines.append(
            f"{fmt_srt_time(float(subtitle['start']))} --> {fmt_srt_time(float(subtitle['end']))}"
        )
        lines.append(str(subtitle["text"]))
        lines.append("")
    srt_path.write_text("\n".join(lines), encoding="utf-8")


async def _synthesize_all(
    slides: list[dict[str, Any]],
    config: ProjectConfig,
    audio_dir: Path,
    reuse: bool,
) -> list[dict[str, Any]]:
    context = SynthContext(
        semaphore=asyncio.Semaphore(TTS_CONCURRENCY),
        config=config,
        audio_dir=audio_dir,
        reuse=reuse,
    )
    tasks = [synthesize_slide(slide, context) for slide in slides]
    return list(await asyncio.gather(*tasks))


def generate_audio(project_dir: Path, reuse: bool = False) -> dict[str, Any]:
    """为项目生成旁白、时间轴、主音轨和 SRT。

    Args:
        project_dir: 项目目录。
        reuse: 为 True 时复用已有 mp3 与 words.json。

    Returns:
        含帧数、时长和字幕条数的摘要。
    """
    config, slides = validate_project(project_dir)
    audio_dir = project_dir / AUDIO_DIR_NAME
    audio_dir.mkdir(exist_ok=True)
    output_dir = project_dir / OUTPUT_DIR_NAME
    output_dir.mkdir(exist_ok=True)

    logger.info("开始配音 project=%s reuse=%s", project_dir, reuse)
    results = asyncio.run(_synthesize_all(slides, config, audio_dir, reuse))
    timeline, master_pcm, subtitles = build_timeline(slides, results, config)

    write_master_wav(
        project_dir / MASTER_WAV_NAME, bytes(master_pcm), config.sample_rate
    )
    (project_dir / TIMELINE_NAME).write_text(
        json.dumps(timeline, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_srt(output_dir / f"{config.output_name}.srt", subtitles)
    summary = {
        "slides": len(slides),
        "frames": timeline["totalFrames"],
        "durationSec": timeline["totalDurationSec"],
        "cues": len(subtitles),
    }
    logger.info(
        "配音完成 slides=%s frames=%s duration=%.2fs cues=%s",
        summary["slides"],
        summary["frames"],
        summary["durationSec"],
        summary["cues"],
    )
    return summary


async def list_voices() -> list[dict[str, str]]:
    """列出 Edge TTS 可用音色。"""
    try:
        voices = await asyncio.wait_for(
            edge_tts.list_voices(),
            timeout=TTS_TIMEOUT_SEC,
        )
    except (asyncio.TimeoutError, OSError) as exc:
        logger.exception("列出音色失败")
        raise AudioSynthesisError("无法获取 Edge TTS 音色列表") from exc
    result: list[dict[str, str]] = []
    for voice in voices:
        result.append(
            {
                "name": str(voice.get("ShortName", "")),
                "locale": str(voice.get("Locale", "")),
                "gender": str(voice.get("Gender", "")),
            }
        )
    return result
