"""浏览器路径探测测试。"""

from __future__ import annotations

from pathlib import Path

from vdoi.browser import resolve_browser_path


def test_resolve_browser_path_when_configured_file_exists(
    tmp_path: Path,
) -> None:
    browser = tmp_path / "msedge.exe"
    browser.write_bytes(b"exe")
    assert resolve_browser_path(str(browser)) == str(browser)


def test_resolve_browser_path_when_configured_missing_falls_back(
    monkeypatch,
) -> None:
    monkeypatch.setattr("vdoi.browser.WINDOWS_BROWSER_CANDIDATES", ())
    assert resolve_browser_path("Z:/missing/msedge.exe") is None
