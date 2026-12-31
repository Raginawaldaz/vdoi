"""定位本机 Edge / Chrome，找不到时回退到 Playwright Chromium。"""

from __future__ import annotations

from pathlib import Path

from vdoi.utils.logger import get_logger

logger = get_logger(__name__)

WINDOWS_BROWSER_CANDIDATES = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
)


def resolve_browser_path(configured_path: str | None) -> str | None:
    """解析可用浏览器可执行文件路径。

    Args:
        configured_path: project.json 中的 browserPath；为空则自动探测。

    Returns:
        可执行文件路径；返回 None 表示使用 Playwright 自带 Chromium。
    """
    if configured_path:
        path = Path(configured_path)
        if path.is_file():
            return str(path)
        logger.warning(
            "配置的 browserPath 不存在，改为自动探测 path=%s", configured_path
        )

    for candidate in WINDOWS_BROWSER_CANDIDATES:
        if candidate.is_file():
            logger.info("使用浏览器 path=%s", candidate)
            return str(candidate)

    logger.warning("未找到 Edge/Chrome，回退到 Playwright Chromium")
    return None
