from pathlib import Path


MAX_ACTIVE_FILE_LINES = 300

ACTIVE_SOURCE_ROOT = Path("src")
EXCLUDED_RELATIVE_PATHS = {
    Path("src/__init__.py"),
    Path("src/adapters/spreadsheets/google_sheets/result_exporter.py"),
    Path("src/adk_agents/geo_spatial_planning_agent/prompt_config.py"),
    Path("src/domain/jobs/models.py"),
    Path("src/services/geo_processing/chunk_flow.py"),
    Path("src/services/geo_processing/chunk_mode_flow.py"),
    Path("src/services/geo_processing/direct_review_pipeline.py"),
    Path("src/services/geo_processing/ingress_orchestrator.py"),
    Path("src/services/geo_processing/selected_chunk_preview.py"),
    Path("src/services/geo_processing/spatial_planning.py"),
    Path("src/services/geo_processing/stage1_candidate_pipeline.py"),
    Path("src/services/geo_processing/two_stage_region_pipeline.py"),
    Path("src/settings.py"),
    Path("src/use_cases/fragment_processing/chunking.py"),
    Path("src/use_cases/fragment_processing/planner.py"),
    Path("src/use_cases/result_export/review_mode_row_builder.py"),
    Path("src/use_cases/task_status/status_messages.py"),
}


def test_active_python_files_do_not_exceed_size_guardrail() -> None:
    violations: list[str] = []

    for path in ACTIVE_SOURCE_ROOT.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        if path in EXCLUDED_RELATIVE_PATHS:
            continue

        line_count = len(path.read_text(encoding="utf-8").splitlines())
        if line_count > MAX_ACTIVE_FILE_LINES:
            violations.append(f"{path} has {line_count} lines")

    assert not violations, "Active Python files exceed size guardrail:\n" + "\n".join(sorted(violations))
