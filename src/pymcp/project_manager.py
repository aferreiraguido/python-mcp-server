import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from .python_model import PythonProject, BuildInfo
from . import build_detector
from . import project_loader
from . import parser
from . import jedi_helper

logger = logging.getLogger(__name__)


class ProjectManager:

    def __init__(self):
        self._entries: dict[str, PythonProject] = {}

    def load(
        self,
        source: str,
        alias: Optional[str] = None,
        expiry_minutes: int = 10,
        type_resolution: bool = False,
    ) -> PythonProject:
        self._remove_expired()

        project_dir = project_loader.resolve_source(source)
        build_info = build_detector.detect(project_dir)
        logger.info("Build detected: %s (%s) for %s", build_info.build_type, build_info.detail, project_dir)

        name = project_dir.name
        if alias is None:
            alias = name

        old = self._entries.pop(name, None)
        if old is not None:
            project_loader.cleanup(old.project_dir)
            logger.info("Replaced previously loaded project '%s'", name)

        project = parser.parse_project(project_dir, build_info)
        project.name = name
        project.alias = alias
        project.expiry_date = datetime.now() + timedelta(minutes=expiry_minutes)

        if type_resolution:
            jedi_helper.init_jedi(project)

        self._entries[name] = project
        logger.info(
            "Project '%s' loaded [alias: %s] (%d modules, %d classes, %d functions)",
            name,
            alias,
            len(project.modules),
            len(project.all_classes),
            len(project.all_functions),
        )
        return project

    def find(self, name_or_alias: str) -> Optional[PythonProject]:
        self._remove_expired()
        for entry in self._entries.values():
            if entry.alias == name_or_alias:
                return entry
        return self._entries.get(name_or_alias)

    def remove(self, name_or_alias: str) -> Optional[PythonProject]:
        entry = self._entries.pop(name_or_alias, None)
        if entry is not None:
            project_loader.cleanup(entry.project_dir)
            logger.info("Unloaded project '%s'", name_or_alias)
        return entry

    def list(self) -> list[PythonProject]:
        self._remove_expired()
        return list(self._entries.values())

    @property
    def count(self) -> int:
        self._remove_expired()
        return len(self._entries)

    def _remove_expired(self) -> None:
        now = datetime.now()
        expired = [
            name for name, entry in self._entries.items()
            if entry.expiry_date is not None and now > entry.expiry_date
        ]
        for name in expired:
            entry = self._entries.pop(name, None)
            if entry is not None:
                project_loader.cleanup(entry.project_dir)
                logger.info("Removed expired project '%s'", name)
