from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ROOT / "src"

FORBIDDEN_USE_CASE_IMPORT_PREFIXES = (
    "google.",
    "google_",
    "telegram",
    "httpx",
    "requests",
    "vertexai",
)


@dataclass(frozen=True)
class ArchitectureViolation:
    path: str
    rule: str
    detail: str


def _iter_python_files(path: Path):
    for file_path in path.rglob("*.py"):
        if "__pycache__" not in file_path.parts:
            yield file_path


def _imports_for_file(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append((node.lineno, node.module))
    return imports


def run_architecture_checks() -> list[ArchitectureViolation]:
    violations: list[ArchitectureViolation] = []

    for file_path in _iter_python_files(SRC_ROOT / "domain"):
        rel = file_path.relative_to(ROOT).as_posix()
        for line, imported in _imports_for_file(file_path):
            if imported.startswith(("src.adapters", "src.entrypoints")):
                violations.append(
                    ArchitectureViolation(
                        path=rel,
                        rule="domain_must_not_import_adapters_or_entrypoints",
                        detail=f"line {line}: imports {imported}",
                    )
                )

    use_cases_root = SRC_ROOT / "use_cases"
    if use_cases_root.exists():
        for file_path in _iter_python_files(use_cases_root):
            rel = file_path.relative_to(ROOT).as_posix()
            for line, imported in _imports_for_file(file_path):
                if imported.startswith(FORBIDDEN_USE_CASE_IMPORT_PREFIXES):
                    violations.append(
                        ArchitectureViolation(
                            path=rel,
                            rule="use_cases_must_not_import_external_sdks",
                            detail=f"line {line}: imports {imported}",
                        )
                    )

    return violations


def to_json(violations: list[ArchitectureViolation]) -> str:
    return json.dumps([asdict(item) for item in violations], indent=2)


def format_report(violations: list[ArchitectureViolation]) -> str:
    if not violations:
        return "Architecture checks passed."
    return "\n".join(f"{item.path}: {item.rule}: {item.detail}" for item in violations)
