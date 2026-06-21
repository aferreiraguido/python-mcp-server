import logging
from pathlib import Path
from typing import Optional

import libcst as cst

from .python_model import (
    ModuleInfo, ClassInfo, FunctionInfo,
    ImportInfo, ParameterInfo, PythonProject, BuildInfo,
)

logger = logging.getLogger(__name__)


def parse_project(project_dir: Path, build_info: BuildInfo) -> PythonProject:
    modules: list[ModuleInfo] = []
    py_files = sorted(project_dir.rglob("*.py"))

    for py_file in py_files:
        if _is_excluded(py_file, project_dir):
            continue
        try:
            module = _parse_file(py_file, project_dir)
            if module:
                modules.append(module)
        except Exception as e:
            logger.warning("Failed to parse %s: %s", py_file, e)

    name = project_dir.name
    return PythonProject(
        name=name,
        alias=name,
        expiry_date=None,
        project_dir=project_dir,
        build_info=build_info,
        modules=modules,
    )


def _is_excluded(path: Path, project_dir: Path) -> bool:
    try:
        rel = path.relative_to(project_dir).as_posix()
    except ValueError:
        return False
    excluded_parts = {
        ".venv", "venv", "env", ".env",
        "__pycache__", ".git", ".hg", ".svn",
        ".tox", ".nox", ".mypy_cache", ".pytest_cache",
        ".ruff_cache", "node_modules", "site-packages",
        "dist", "build",
    }
    parts = set(rel.split("/"))
    if parts & excluded_parts:
        return True
    if ".egg-info" in rel:
        return True
    return rel.startswith(".")


def _parse_file(py_file: Path, project_dir: Path) -> Optional[ModuleInfo]:
    source = py_file.read_text(encoding="utf-8", errors="replace")
    if not source.strip():
        return None

    try:
        module_cst = cst.parse_module(source)
    except Exception:
        return None

    pos_map = {}
    wrapper = None
    try:
        from libcst.metadata import MetadataWrapper, PositionProvider
        wrapper = MetadataWrapper(module_cst)
        pos_map = wrapper.resolve(PositionProvider)
    except Exception:
        pass

    visitor = _ModuleVisitor(module_cst, pos_map)
    if wrapper is not None:
        wrapper.visit(visitor)
    else:
        module_cst.visit(visitor)

    package = _resolve_package(py_file, project_dir)

    return ModuleInfo(
        path=py_file,
        package=package,
        docstring=visitor.docstring,
        classes=visitor.classes,
        functions=visitor.functions,
        imports=visitor.imports,
        variables=visitor.variables,
    )


def _resolve_package(py_file: Path, project_dir: Path) -> str:
    try:
        rel = py_file.relative_to(project_dir).with_suffix("")
        parts = list(rel.parts)
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
        return ".".join(parts)
    except ValueError:
        return py_file.stem


class _ModuleVisitor(cst.CSTVisitor):

    def __init__(self, module: cst.Module, pos_map: dict = {}):
        self._module = module
        self._pos_map = pos_map
        self.imports: list[ImportInfo] = []
        self.classes: list[ClassInfo] = []
        self.functions: list[FunctionInfo] = []
        self.variables: list[str] = []
        self.docstring: Optional[str] = None
        self._current_class: Optional[ClassInfo] = None
        self._first_stmt = True

    def visit_Module(self, node: cst.Module) -> Optional[bool]:
        return True

    def visit_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> Optional[bool]:
        for stmt in node.body:
            if isinstance(stmt, cst.Expr):
                val = stmt.value
                if isinstance(val, cst.SimpleString):
                    if self._first_stmt:
                        try:
                            self.docstring = eval(val.value)
                        except Exception:
                            self.docstring = val.value
            elif isinstance(stmt, cst.AnnAssign):
                target = stmt.target
                if isinstance(target, cst.Name):
                    self.variables.append(target.value)
            elif isinstance(stmt, cst.Assign):
                for target in stmt.targets:
                    t = target.target
                    if isinstance(t, cst.Name):
                        if t.value not in self.variables:
                            self.variables.append(t.value)
        return True

    def leave_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> None:
        if self._first_stmt:
            self._first_stmt = False

    def visit_Import(self, node: cst.Import) -> Optional[bool]:
        names = []
        for imp in node.names:
            name = _get_full_name(imp.name)
            alias = imp.asname.name if imp.asname else None
            names.append((name, alias))
        self.imports.append(ImportInfo(
            module="",
            names=names,
            is_from_import=False,
        ))
        return True

    def visit_ImportFrom(self, node: cst.ImportFrom) -> Optional[bool]:
        module = _get_full_name(node.module) if node.module else ""
        names = []
        for imp in node.names:
            alias = imp.asname.name if imp.asname else None
            names.append((_get_full_name(imp.name), alias))
        self.imports.append(ImportInfo(
            module=module,
            names=names,
            is_from_import=True,
        ))
        return True

    def visit_FunctionDef(self, node: cst.FunctionDef) -> Optional[bool]:
        func = _extract_function(node, self._module, self._pos_map, is_method=self._current_class is not None)
        if self._current_class is not None:
            self._current_class.methods.append(func)
        else:
            self.functions.append(func)
        return False

    def visit_ClassDef(self, node: cst.ClassDef) -> Optional[bool]:
        cls = _extract_class(node, self._module, self._pos_map)
        self._current_class = cls
        return True

    def leave_ClassDef(self, node: cst.ClassDef) -> None:
        if self._current_class is not None:
            self.classes.append(self._current_class)
            self._current_class = None


def _get_full_name(name_node) -> str:
    if isinstance(name_node, cst.Subscript):
        value = _get_full_name(name_node.value)
        slices = []
        for element in name_node.slice:
            if isinstance(element.slice, cst.Index):
                slices.append(_get_full_name(element.slice.value))
            elif isinstance(element.slice, cst.Slice):
                slices.append(":")
        return f"{value}[{', '.join(slices)}]"
    if isinstance(name_node, cst.BinaryOperation):
        left = _get_full_name(name_node.left)
        right = _get_full_name(name_node.right)
        op = "|"
        return f"{left} {op} {right}"
    if isinstance(name_node, cst.Attribute):
        parts = []
        current = name_node
        while isinstance(current, cst.Attribute):
            parts.append(current.attr.value)
            current = current.value
        if isinstance(current, cst.Name):
            parts.append(current.value)
        return ".".join(reversed(parts))
    if isinstance(name_node, cst.Name):
        return name_node.value
    if isinstance(name_node, str):
        return name_node
    if isinstance(name_node, cst.Integer):
        return str(name_node.value)
    if isinstance(name_node, cst.Float):
        return str(name_node.value)
    if isinstance(name_node, cst.SimpleString):
        try:
            return eval(name_node.value)
        except Exception:
            return name_node.value
    if isinstance(name_node, cst.ConcatenatedString):
        return _get_full_name(name_node.left) + _get_full_name(name_node.right)
    if isinstance(name_node, cst.List):
        items = [_get_full_name(e.value) for e in name_node.elements] if name_node.elements else []
        return "[" + ", ".join(items) + "]"
    if isinstance(name_node, cst.Dict):
        return "{...}"
    if isinstance(name_node, cst.Tuple):
        items = [_get_full_name(e.value) for e in name_node.elements] if name_node.elements else []
        return "(" + ", ".join(items) + ")"
    if isinstance(name_node, cst.Call):
        func_name = _get_full_name(name_node.func)
        args = ", ".join(_get_full_name(a.value) for a in name_node.args)
        return f"{func_name}({args})"
    if isinstance(name_node, cst.UnaryOperation):
        op = "+" if isinstance(name_node.operator, cst.Plus) else "-" if isinstance(name_node.operator, cst.Minus) else "not"
        return f"{op}{_get_full_name(name_node.operand)}"
    if hasattr(name_node, 'value') and isinstance(name_node.value, str):
        return name_node.value
    try:
        return name_node.code
    except Exception:
        return str(name_node)


def _extract_decorators(decorators) -> list[str]:
    result = []
    for dec in decorators:
        dec_name = _get_full_name(dec.decorator)
        result.append(f"@{dec_name}")
    return result


def _extract_parameters(params_node) -> list[ParameterInfo]:
    params = []
    for param in params_node.params:
        if isinstance(param, cst.Param):
            name = param.name.value
            type_hint = None
            if param.annotation:
                type_hint = _get_full_name(param.annotation.annotation)
            default_value = None
            if param.default:
                try:
                    default_value = _get_full_name(param.default)
                except Exception:
                    try:
                        default_value = param.default.code
                    except Exception:
                        pass
            params.append(ParameterInfo(
                name=name,
                type_hint=type_hint,
                default_value=default_value,
            ))
    return params


def _get_node_lines(node, body_node, pos_map):
    pos = pos_map.get(node)
    if pos:
        end_pos = pos_map.get(body_node)
        return pos.start.line, (end_pos.end.line if end_pos else pos.end.line)
    return 0, 0


def _extract_return_type(returns_node) -> Optional[str]:
    if returns_node is None:
        return None
    return _get_full_name(returns_node.annotation) if returns_node.annotation else None


def _extract_function(node: cst.FunctionDef, module: cst.Module, pos_map: dict = {}, is_method: bool = False) -> FunctionInfo:
    name = node.name.value
    decorators = _extract_decorators(node.decorators)

    params = _extract_parameters(node.params)
    return_type = _extract_return_type(node.returns)

    body_text = ""
    try:
        body_text = module.code_for_node(node.body)
    except Exception:
        pass

    docstring = None
    body = node.body
    if isinstance(body, cst.IndentedBlock):
        stmts = body.body
        if stmts:
            first = stmts[0]
            if isinstance(first, cst.SimpleStatementLine):
                for inner in first.body:
                    if isinstance(inner, cst.Expr) and isinstance(inner.value, cst.SimpleString):
                        try:
                            docstring = eval(inner.value.value)
                        except Exception:
                            docstring = inner.value.value
                        break

    is_async = getattr(node, "asynchronous", None) is not None

    is_static = any("staticmethod" in d for d in decorators)
    is_classmethod = any("classmethod" in d for d in decorators)

    sig_parts = [name]
    if params:
        sig_parts.append("(" + ", ".join(
            f"{p.name}: {p.type_hint}" if p.type_hint else p.name
            for p in params
        ) + ")")
    else:
        sig_parts.append("()")
    if return_type:
        sig_parts.append(f" -> {return_type}")

    signature = "".join(sig_parts)

    start_line, end_line = _get_node_lines(node, node.body, pos_map)

    return FunctionInfo(
        name=name,
        signature=signature,
        decorators=decorators,
        docstring=docstring,
        body_text=body_text,
        parameters=params,
        return_type=return_type,
        is_async=is_async,
        is_method=is_method,
        is_static=is_static,
        is_classmethod=is_classmethod,
        start_line=start_line,
        end_line=end_line,
    )


def _extract_class(node: cst.ClassDef, module: cst.Module, pos_map: dict = {}) -> ClassInfo:
    name = node.name.value
    bases = []
    if node.bases:
        for base in node.bases:
            bases.append(_get_full_name(base.value))

    decorators = _extract_decorators(node.decorators)

    docstring = None
    body = node.body
    if isinstance(body, cst.IndentedBlock):
        stmts = body.body
        if stmts:
            first = stmts[0]
            if isinstance(first, cst.SimpleStatementLine):
                for inner in first.body:
                    if isinstance(inner, cst.Expr) and isinstance(inner.value, cst.SimpleString):
                        try:
                            docstring = eval(inner.value.value)
                        except Exception:
                            docstring = inner.value.value
                        break

    start_line, end_line = _get_node_lines(node, node.body, pos_map)

    return ClassInfo(
        name=name,
        bases=bases,
        decorators=decorators,
        docstring=docstring,
        methods=[],
        class_vars=[],
        start_line=start_line,
        end_line=end_line,
    )
