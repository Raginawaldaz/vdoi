"""仓库根目录解析与项目路径围栏。"""

from __future__ import annotations

from pathlib import Path

from vdoi.core.constants import ALLOWED_PROJECT_PARENTS
from vdoi.core.exceptions import PathJailError


def get_repo_root() -> Path:
    """返回 VDOI 仓库根目录。"""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").is_file() and (parent / "templates").is_dir():
            return parent
    return here.parents[3]


def resolve_workspace_project(raw_path: str) -> Path:
    """把用户给出的项目路径限制在 examples/ 或 projects/ 下。

    Args:
        raw_path: 相对仓库或绝对路径。

    Returns:
        解析后的项目目录。

    Raises:
        PathJailError: 路径为空或不在允许范围内。
    """
    if not raw_path or not str(raw_path).strip():
        raise PathJailError("项目路径不能为空")

    repo_root = get_repo_root()
    candidate = Path(raw_path)
    resolved = (
        candidate.resolve()
        if candidate.is_absolute()
        else (repo_root / candidate).resolve()
    )
    allowed_roots = [(repo_root / name).resolve() for name in ALLOWED_PROJECT_PARENTS]
    if not any(
        _is_within(resolved, root) and resolved != root for root in allowed_roots
    ):
        raise PathJailError("项目路径必须位于仓库的 examples/ 或 projects/ 子目录内")
    return resolved


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True
