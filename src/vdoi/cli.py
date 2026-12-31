"""VDOI 命令行：建项、校验、配音、预览与渲染。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from vdoi.audio import generate_audio, list_voices
from vdoi.core.exceptions import AppError, InfrastructureError
from vdoi.core.paths import resolve_workspace_project
from vdoi.project import init_project, project_status
from vdoi.render import render_full, render_preview
from vdoi.schema import validate_project
from vdoi.utils.logger import get_logger

logger = get_logger(__name__)


def _print_json(payload: object) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vdoi", description="幻灯片教程片工作流")
    sub = parser.add_subparsers(dest="command", required=True)

    init_parser = sub.add_parser("init", help="创建新项目")
    init_parser.add_argument("project_dir")
    init_parser.add_argument("--title", required=True)
    init_parser.add_argument("--output-name", required=True)

    for name in ("validate", "audio", "preview", "status"):
        cmd = sub.add_parser(name)
        cmd.add_argument("project_dir")
        if name == "audio":
            cmd.add_argument("--reuse-audio", action="store_true")

    render_parser = sub.add_parser("render")
    render_parser.add_argument("project_dir")
    render_parser.add_argument("--workers", type=int, default=None)

    sub.add_parser("voices")
    return parser


def _run_command(args: argparse.Namespace) -> int:
    if args.command == "voices":
        voices = asyncio.run(list_voices())
        _print_json(voices)
        return 0

    project_dir = resolve_workspace_project(args.project_dir)
    if args.command == "init":
        _print_json(init_project(project_dir, args.title, args.output_name))
        return 0
    if args.command == "validate":
        config, slides = validate_project(project_dir)
        _print_json({"ok": True, "title": config.title, "slides": len(slides)})
        return 0
    if args.command == "audio":
        _print_json(generate_audio(project_dir, reuse=args.reuse_audio))
        return 0
    if args.command == "preview":
        _print_json({"previews": render_preview(project_dir)})
        return 0
    if args.command == "render":
        _print_json(render_full(project_dir, workers=args.workers))
        return 0
    _print_json(project_status(project_dir))
    return 0


def main() -> None:
    """解析命令行并执行对应工作流步骤。"""
    parser = _build_parser()
    args = parser.parse_args()
    try:
        raise SystemExit(_run_command(args))
    except (AppError, InfrastructureError) as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
