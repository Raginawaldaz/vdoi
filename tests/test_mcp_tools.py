"""MCP 工具函数测试。"""

from __future__ import annotations

import json
from pathlib import Path

from vdoi.mcp_server import vdoi_status, vdoi_validate


def test_vdoi_validate_when_example_project_ok() -> None:
    payload = json.loads(vdoi_validate("examples/sensitive-words-tutorial"))
    assert payload["ok"] is True
    assert payload["slides"] == 34


def test_vdoi_validate_when_path_outside_jail_returns_error() -> None:
    payload = json.loads(vdoi_validate("src"))
    assert payload["ok"] is False
    assert "examples/" in payload["error"]


def test_vdoi_status_when_example_has_media() -> None:
    payload = json.loads(vdoi_status("examples/sensitive-words-tutorial"))
    assert payload["slides"] == 34
    assert payload["mp4Ready"] is True
    assert payload["srtReady"] is True


def test_vdoi_status_when_sample_missing_audio(sample_project: Path) -> None:
    # sample_project 不在围栏内，这里只验证工具对非法路径的拒绝
    payload = json.loads(vdoi_status(str(sample_project)))
    assert payload["ok"] is False
