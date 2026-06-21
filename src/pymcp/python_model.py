from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class ParameterInfo:
    name: str
    type_hint: Optional[str] = None
    default_value: Optional[str] = None


@dataclass
class FunctionInfo:
    name: str
    signature: str
    decorators: list[str]
    docstring: Optional[str]
    body_text: str
    parameters: list[ParameterInfo]
    return_type: Optional[str]
    is_async: bool = False
    is_method: bool = False
    is_static: bool = False
    is_classmethod: bool = False
    start_line: int = 0
    end_line: int = 0


@dataclass
class ClassInfo:
    name: str
    bases: list[str]
    decorators: list[str]
    docstring: Optional[str]
    methods: list[FunctionInfo]
    class_vars: list[str]
    start_line: int = 0
    end_line: int = 0


@dataclass
class ImportInfo:
    module: str
    names: list[tuple[str, Optional[str]]]
    is_from_import: bool = False


@dataclass
class ModuleInfo:
    path: Path
    package: str
    docstring: Optional[str]
    classes: list[ClassInfo]
    functions: list[FunctionInfo]
    imports: list[ImportInfo]
    variables: list[str]


@dataclass
class BuildInfo:
    build_type: str
    detail: str
    project_dir: Path
    python_version: Optional[str] = None
    dependencies: list[str] = field(default_factory=list)
    dev_dependencies: list[str] = field(default_factory=list)


@dataclass
class PythonProject:
    name: str
    alias: str
    expiry_date: Optional[datetime]
    project_dir: Path
    build_info: BuildInfo
    modules: list[ModuleInfo]
    loaded_at: datetime = field(default_factory=datetime.now)
    jedi_project: Optional[object] = None

    @property
    def all_classes(self) -> list[ClassInfo]:
        return [c for m in self.modules for c in m.classes]

    @property
    def all_functions(self) -> list[FunctionInfo]:
        result = []
        for m in self.modules:
            result.extend(m.functions)
            for c in m.classes:
                result.extend(c.methods)
        return result

    @property
    def all_imports(self) -> list[ImportInfo]:
        return [imp for m in self.modules for imp in m.imports]

    @property
    def all_decorators(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for f in self.all_functions:
            for d in f.decorators:
                counts[d] = counts.get(d, 0) + 1
        for c in self.all_classes:
            for d in c.decorators:
                counts[d] = counts.get(d, 0) + 1
        return counts
