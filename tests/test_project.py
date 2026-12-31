"""项目脚手架与状态测试。"""

from __future__ import annotations

from pathlib import Path

from vdoi.project import init_project, project_status
from vdoi.schema import validate_project


def test_init_project_when_new_dir_writes_templates(tmp_path: Path) -> None:
    project_dir = tmp_path / "fresh"
    result = init_project(project_dir, "新教程", "fresh")
    assert Path(result["projectJson"]).is_file()
    config, slides = validate_project(project_dir)
    assert config.output_name == "fresh"
    assert slides[0]["type"] == "cover"


def test_project_status_when_outputs_missing_reports_flags(
    sample_project: Path,
) -> None:
    status = project_status(sample_project)
    assert status["audioReady"] is False
    assert status["timelineReady"] is False
    assert status["mp4Ready"] is False
