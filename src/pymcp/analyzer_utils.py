import logging
import os
import re
from pathlib import Path
from typing import Optional

import libcst as cst

logger = logging.getLogger(__name__)

EXCLUDED_DIRS = {
    ".venv", "venv", "env", ".env",
    "__pycache__", ".git", ".hg", ".svn",
    ".tox", ".nox", ".mypy_cache", ".pytest_cache",
    ".ruff_cache", "node_modules", "site-packages",
    "dist", "build", ".egg-info", ".mypy", ".pytest",
    ".gitignore", ".editorconfig",
}


def get_py_files(project_dir: Path) -> list[Path]:
    py_files = []
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                py_files.append(Path(root) / f)
    return sorted(py_files)


def get_py_files_in_dir(project_dir: Path, subdir: str) -> list[Path]:
    target = project_dir / subdir
    if not target.is_dir():
        return []
    return get_py_files(target)


def parse_module(filepath: Path) -> Optional[cst.Module]:
    try:
        source = filepath.read_text(encoding="utf-8", errors="replace")
        if not source.strip():
            return None
        return cst.parse_module(source)
    except Exception as e:
        logger.debug("Failed to parse %s: %s", filepath, e)
        return None


def get_rel_path(filepath: Path, project_dir: Path) -> str:
    try:
        return str(filepath.relative_to(project_dir))
    except ValueError:
        return str(filepath)


def name_from_call(node) -> Optional[str]:
    if isinstance(node, cst.Name):
        return node.value
    if isinstance(node, cst.Attribute):
        parts = []
        current = node
        while isinstance(current, cst.Attribute):
            parts.append(current.attr.value)
            current = current.value
        if isinstance(current, cst.Name):
            parts.append(current.value)
        return ".".join(reversed(parts))
    return None


def is_test_file(filepath: Path) -> bool:
    name = filepath.name
    return name.startswith("test_") or name.endswith("_test.py") or name == "tests.py"


def is_init_file(filepath: Path) -> bool:
    return filepath.name == "__init__.py"


def read_file_safe(filepath: Path) -> str:
    try:
        return filepath.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""
