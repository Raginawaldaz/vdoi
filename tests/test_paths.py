"""项目路径围栏测试。"""

from __future__ import annotations

import pytest

from vdoi.core.exceptions import PathJailError
from vdoi.core.paths import get_repo_root, resolve_workspace_project


def test_resolve_workspace_project_when_under_examples_ok() -> None:
    path = resolve_workspace_project("examples/sensitive-words-tutorial")
    assert path == (get_repo_root() / "examples" / "sensitive-words-tutorial").resolve()


def test_resolve_workspace_project_when_outside_repo_raises() -> None:
    with pytest.raises(PathJailError):
        resolve_workspace_project(str(get_repo_root() / "src"))


def test_resolve_workspace_project_when_empty_raises() -> None:
    with pytest.raises(PathJailError):
        resolve_workspace_project("  ")
