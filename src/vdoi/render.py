"""按时间轴驱动演示页，预览关键帧或渲染成片。"""

from __future__ import annotations

import concurrent.futures
import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import imageio_ffmpeg
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from vdoi.browser import resolve_browser_path
from vdoi.core.config import load_project_config
from vdoi.core.constants import (
    ASSETS_DIR_NAME,
    FFMPEG_TIMEOUT_SEC,
    MASTER_WAV_NAME,
    OUTPUT_DIR_NAME,
    PRESENTATION_NAME,
    PREVIEW_DIR_NAME,
    PREVIEW_PROGRESS_STEP,
    PREVIEW_RATIO_BY_TYPE,
    TIMELINE_NAME,
)
from vdoi.core.exceptions import BrowserRenderError, MediaDecodeError, ValidationError
from vdoi.core.paths import get_repo_root
from vdoi.schema import validate_project
from vdoi.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class RenderJob:
    """单个渲染进程所需的只读参数。"""

    chunk_index: int
    start_frame: int
    end_frame: int
    timeline_json: str
    images: list[str]
    out_chunk_mp4: str
    html_uri: str
    browser_path: str | None
    width: int
    height: int
    ffmpeg_exe: str
    fps: int


def load_timeline(project_dir: Path) -> dict[str, Any]:
    """读取项目时间轴。"""
    timeline_path = project_dir / TIMELINE_NAME
    if not timeline_path.is_file():
        raise ValidationError(f"未找到时间轴，请先生成配音: {timeline_path}")
    try:
        payload = json.loads(timeline_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        logger.exception("timeline.json 解析失败 path=%s", timeline_path)
        raise ValidationError("timeline.json 不是合法 JSON") from exc
    if not isinstance(payload, dict) or "slides" not in payload:
        raise ValidationError("timeline.json 缺少 slides")
    return payload


def unique_images(timeline: dict[str, Any]) -> list[str]:
    """收集时间轴中出现过的截图文件名。"""
    images: list[str] = []
    for slide in timeline["slides"]:
        image_name = slide.get("image")
        if isinstance(image_name, str) and image_name not in images:
            images.append(image_name)
    return images


def pick_preview_targets(timeline: dict[str, Any]) -> list[tuple[str, float]]:
    """为每种页面类型挑选一张代表预览帧。"""
    seen_types: set[str] = set()
    targets: list[tuple[str, float]] = []
    for slide in timeline["slides"]:
        slide_type = str(slide.get("type", ""))
        slide_id = str(slide.get("id", ""))
        if slide_type in seen_types and slide_type != "zoom_focus":
            continue
        seen_types.add(slide_type)
        ratio = PREVIEW_RATIO_BY_TYPE.get(slide_type, 0.55)
        targets.append((slide_id, ratio))
    return targets


def prepare_presentation(project_dir: Path, title: str) -> Path:
    """把通用演示页复制到项目目录，并写入标题。"""
    template_path = get_repo_root() / "templates" / PRESENTATION_NAME
    if not template_path.is_file():
        raise ValidationError(f"缺少画面模板: {template_path}")
    html = template_path.read_text(encoding="utf-8")
    html = html.replace("<title>教程演示</title>", f"<title>{title}</title>")
    target = project_dir / PRESENTATION_NAME
    target.write_text(html, encoding="utf-8")
    assets_dir = project_dir / ASSETS_DIR_NAME
    if not assets_dir.is_dir():
        raise ValidationError(f"缺少素材目录: {assets_dir}")
    return target


def _launch_page(
    playwright: Any, job_like: RenderJob | dict[str, Any]
) -> tuple[Any, Any]:
    if isinstance(job_like, RenderJob):
        browser_path = job_like.browser_path
        width = job_like.width
        height = job_like.height
        html_uri = job_like.html_uri
        images = job_like.images
        timeline = json.loads(job_like.timeline_json)
    else:
        browser_path = job_like["browser_path"]
        width = job_like["width"]
        height = job_like["height"]
        html_uri = job_like["html_uri"]
        images = job_like["images"]
        timeline = job_like["timeline"]

    launch_kwargs: dict[str, Any] = {"headless": True}
    if browser_path:
        launch_kwargs["executable_path"] = browser_path
    try:
        browser = playwright.chromium.launch(**launch_kwargs)
        page = browser.new_page(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
        )
        page.goto(html_uri, wait_until="load", timeout=30_000)
        page.evaluate("async (imgs) => { await window.preloadAssets(imgs); }", images)
        page.evaluate("(tl) => { window.setTimeline(tl); }", timeline)
    except PlaywrightError as exc:
        logger.exception("浏览器页面初始化失败")
        raise BrowserRenderError("无法打开演示页进行渲染") from exc
    return browser, page


def render_preview(project_dir: Path) -> list[str]:
    """截取代表页预览图，返回 PNG 路径列表。"""
    config, _slides = validate_project(project_dir)
    timeline = load_timeline(project_dir)
    html_path = prepare_presentation(project_dir, config.title)
    preview_dir = project_dir / PREVIEW_DIR_NAME
    preview_dir.mkdir(exist_ok=True)
    images = unique_images(timeline)
    browser_path = resolve_browser_path(config.browser_path)
    saved: list[str] = []
    by_id = {slide["id"]: slide for slide in timeline["slides"]}

    try:
        with sync_playwright() as playwright:
            browser, page = _launch_page(
                playwright,
                {
                    "browser_path": browser_path,
                    "width": config.width,
                    "height": config.height,
                    "html_uri": html_path.as_uri(),
                    "images": images,
                    "timeline": timeline,
                },
            )
            for slide_id, ratio in pick_preview_targets(timeline):
                slide = by_id[slide_id]
                timestamp = slide["startSec"] + slide["durationSec"] * ratio
                page.evaluate("(sec) => { window.renderAt(sec); }", timestamp)
                out_png = preview_dir / f"{slide_id}.png"
                page.screenshot(path=str(out_png), type="png")
                saved.append(str(out_png))
                logger.info("预览已保存 file=%s t=%.2fs", out_png.name, timestamp)
            browser.close()
    except PlaywrightError as exc:
        logger.exception("预览截图失败 project=%s", project_dir)
        raise BrowserRenderError("预览渲染失败") from exc
    return saved


def _chunk_ffmpeg_cmd(job: RenderJob) -> list[str]:
    return [
        job.ffmpeg_exe,
        "-y",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-r",
        str(job.fps),
        "-i",
        "pipe:0",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "17",
        "-preset",
        "medium",
        "-r",
        str(job.fps),
        "-video_track_timescale",
        "90000",
        job.out_chunk_mp4,
    ]


def _capture_chunk_frames(job: RenderJob, stdin: Any) -> None:
    with sync_playwright() as playwright:
        browser, page = _launch_page(playwright, job)
        total = job.end_frame - job.start_frame
        for offset, frame_idx in enumerate(range(job.start_frame, job.end_frame)):
            timestamp = (frame_idx + 0.5) / job.fps
            page.evaluate("(sec) => { window.renderAt(sec); }", timestamp)
            stdin.write(page.screenshot(type="png"))
            if (offset + 1) % PREVIEW_PROGRESS_STEP == 0 or (offset + 1) == total:
                logger.info(
                    "worker=%s progress=%s/%s",
                    job.chunk_index,
                    offset + 1,
                    total,
                )
        browser.close()


def render_chunk(job: RenderJob) -> str:
    """渲染一段连续帧并编码为临时 MP4。"""
    proc = subprocess.Popen(
        _chunk_ffmpeg_cmd(job),
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    if proc.stdin is None:
        raise MediaDecodeError("无法打开 FFmpeg 输入管道")

    try:
        _capture_chunk_frames(job, proc.stdin)
    except PlaywrightError as exc:
        proc.kill()
        logger.exception("分段渲染失败 chunk=%s", job.chunk_index)
        raise BrowserRenderError(f"分段渲染失败: {job.chunk_index}") from exc

    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    return_code = proc.wait()
    if return_code != 0:
        raise MediaDecodeError(
            f"分段编码失败 chunk={job.chunk_index} code={return_code}: {stderr}"
        )
    return job.out_chunk_mp4


def split_chunks(
    timeline: dict[str, Any],
    workers: int,
    project_dir: Path,
    job_base: dict[str, Any],
) -> list[RenderJob]:
    """按幻灯片边界把总帧数切成多段。"""
    slides = timeline["slides"]
    total_frames = int(timeline["totalFrames"])
    worker_count = max(1, min(workers, len(slides)))
    target_per_worker = total_frames / worker_count
    chunks: list[RenderJob] = []
    chunk_start = 0
    for index, slide in enumerate(slides):
        is_last = index == len(slides) - 1
        reached = slide["endFrame"] >= target_per_worker * (len(chunks) + 1)
        if is_last or (len(chunks) < worker_count - 1 and reached):
            chunk_index = len(chunks)
            chunks.append(
                RenderJob(
                    chunk_index=chunk_index,
                    start_frame=chunk_start,
                    end_frame=int(slide["endFrame"]),
                    out_chunk_mp4=str(project_dir / f"_chunk_{chunk_index}.mp4"),
                    **job_base,
                )
            )
            chunk_start = int(slide["endFrame"])
    return chunks


def _concat_and_mux(
    project_dir: Path,
    chunk_paths: list[str],
    output_mp4: Path,
    ffmpeg_exe: str,
) -> None:
    concat_txt = project_dir / "_concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{Path(path).name}'" for path in chunk_paths),
        encoding="utf-8",
    )
    command = [
        ffmpeg_exe,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_txt),
        "-i",
        str(project_dir / MASTER_WAV_NAME),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    try:
        subprocess.run(command, check=True, timeout=FFMPEG_TIMEOUT_SEC * 10)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        logger.exception("成片封装失败 path=%s", output_mp4)
        raise MediaDecodeError("无法拼接视频并混入音轨") from exc
    finally:
        concat_txt.unlink(missing_ok=True)
        for path in chunk_paths:
            Path(path).unlink(missing_ok=True)


def render_full(project_dir: Path, workers: int | None = None) -> dict[str, Any]:
    """渲染完整成片并返回输出摘要。"""
    config = load_project_config(project_dir)
    timeline = load_timeline(project_dir)
    wav_path = project_dir / MASTER_WAV_NAME
    if not wav_path.is_file():
        raise ValidationError("缺少 master_audio.wav，请先生成配音")

    html_path = prepare_presentation(project_dir, config.title)
    output_dir = project_dir / OUTPUT_DIR_NAME
    output_dir.mkdir(exist_ok=True)
    output_mp4 = output_dir / f"{config.output_name}.mp4"
    worker_count = workers if workers is not None else config.workers
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    job_base = {
        "timeline_json": json.dumps(timeline, ensure_ascii=False),
        "images": unique_images(timeline),
        "html_uri": html_path.as_uri(),
        "browser_path": resolve_browser_path(config.browser_path),
        "width": config.width,
        "height": config.height,
        "ffmpeg_exe": ffmpeg_exe,
        "fps": int(timeline["fps"]),
    }
    chunks = split_chunks(timeline, worker_count, project_dir, job_base)
    logger.info(
        "开始渲染 frames=%s duration=%.2fs workers=%s",
        timeline["totalFrames"],
        timeline["totalDurationSec"],
        len(chunks),
    )
    started = time.time()
    with concurrent.futures.ProcessPoolExecutor(max_workers=len(chunks)) as executor:
        chunk_paths = list(executor.map(render_chunk, chunks))
    _concat_and_mux(project_dir, chunk_paths, output_mp4, ffmpeg_exe)
    elapsed = time.time() - started
    logger.info("渲染完成 elapsed=%.1fs path=%s", elapsed, output_mp4)
    srt_src = output_dir / f"{config.output_name}.srt"
    return {
        "mp4Path": str(output_mp4),
        "srtPath": str(srt_src) if srt_src.is_file() else "",
        "frames": timeline["totalFrames"],
        "durationSec": timeline["totalDurationSec"],
        "elapsedSec": round(elapsed, 1),
    }
