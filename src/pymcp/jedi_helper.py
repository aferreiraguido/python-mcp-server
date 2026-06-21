import logging
from pathlib import Path
from typing import Optional

from .python_model import PythonProject

logger = logging.getLogger(__name__)


def init_jedi(project: PythonProject) -> None:
    import jedi
    try:
        jedi_project = jedi.Project(
            path=str(project.project_dir),
            added_sys_path=[],
            smart_sys_path=True,
        )
        project.jedi_project = jedi_project
        logger.info("Jedi project initialized for %s", project.name)
    except Exception as e:
        logger.warning("Failed to initialize Jedi for %s: %s", project.name, e)
        project.jedi_project = None


def has_jedi(project: PythonProject) -> bool:
    return project.jedi_project is not None


def find_definition(project: PythonProject, symbol: str, module_path: Optional[str] = None):
    if not has_jedi(project):
        return None
    import jedi
    try:
        script = _get_script(project, module_path)
        if script is None:
            return None
        defs = script.goto_definitions()
        results = []
        for d in defs:
            if d.is_definition():
                results.append({
                    "name": d.full_name or d.name,
                    "type": d.type,
                    "module_path": str(d.module_path) if d.module_path else None,
                    "line": d.line,
                    "column": d.column,
                    "description": d.description,
                })
        return results
    except Exception as e:
        logger.warning("Jedi find_definition failed: %s", e)
        return None


def find_references(project: PythonProject, symbol: str, module_path: Optional[str] = None):
    if not has_jedi(project):
        return None
    import jedi
    try:
        script = _get_script(project, module_path)
        if script is None:
            return None
        refs = script.get_references()
        results = []
        for r in refs:
            results.append({
                "name": r.name,
                "module_path": str(r.module_path) if r.module_path else None,
                "line": r.line,
                "column": r.column,
                "description": r.description,
            })
        return results
    except Exception as e:
        logger.warning("Jedi find_references failed: %s", e)
        return None


def get_type_info(project: PythonProject, symbol: str, module_path: Optional[str] = None):
    if not has_jedi(project):
        return None
    import jedi
    try:
        script = _get_script(project, module_path)
        if script is None:
            return None
        defs = script.goto_definitions()
        results = []
        for d in defs:
            results.append({
                "name": d.full_name or d.name,
                "type": d.type,
                "description": d.description,
                "docstring": d.docstring(),
            })
        return results
    except Exception as e:
        logger.warning("Jedi get_type_info failed: %s", e)
        return None


def _get_script(project: PythonProject, module_path: Optional[str] = None):
    import jedi
    if module_path:
        full_path = project.project_dir / module_path
        if full_path.exists():
            with open(full_path) as f:
                source = f.read()
            return jedi.Script(code=source, path=str(full_path), project=project.jedi_project)
    return None
