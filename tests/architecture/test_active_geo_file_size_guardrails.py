from pathlib import Path


MAX_ACTIVE_FILE_LINES = 300

ACTIVE_SOURCE_ROOT = Path("src")
EXCLUDED_RELATIVE_PATHS = {
    Path("src/__init__.py"),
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
