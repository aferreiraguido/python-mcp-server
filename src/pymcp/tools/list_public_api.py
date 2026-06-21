import logging
from collections import defaultdict

import libcst as cst

from ..analyzer_utils import get_py_files, parse_module, get_rel_path, name_from_call, is_init_file

logger = logging.getLogger(__name__)


def register(mcp, manager):

    @mcp.tool(
        name="list_public_api",
        description="Shows the public API surface: __all__ exports, __init__.py re-exports, and non-underscore-prefixed top-level definitions.",
    )
    def list_public_api(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Public API: {entry.alias}\n"]
        project_dir = entry.project_dir
        all_py = get_py_files(project_dir)

        all_exports: list[tuple[str, str, int]] = []
        init_files: list[tuple[str, list[str]]] = []
        top_level_public: list[tuple[str, str, str, int]] = []
        all_defined: list[str] = []
        package_names: set[str] = set()

        for py_file in all_py:
            if "/." in str(py_file) or ".egg-info" in str(py_file):
                continue
            mod = parse_module(py_file)
            if mod is None:
                continue
            rel = get_rel_path(py_file, project_dir)
            package = rel.replace("/", ".").replace(".py", "").replace(".__init__", "")

            if is_init_file(py_file):
                package_names.add(package)

            visitor = _PublicAPIVisitor(mod)
            try:
                mod.visit(visitor)
            except Exception as e:
                logger.debug("Visitor error in %s: %s", py_file, e)
                continue

            if visitor.all_exports:
                if is_init_file(py_file):
                    init_files.append((rel, visitor.all_exports))
                for name_str in visitor.all_exports:
                    all_exports.append((name_str, rel, 0))
                    all_defined.append(name_str)
            elif is_init_file(py_file):
                init_files.append((rel, visitor.init_imports))

            for def_name, def_kind in visitor.public_defs:
                if def_name not in ["__init__", "__new__"]:
                    top_level_public.append((def_name, def_kind, rel, visitor.public_lines.get(def_name, 0)))

        if init_files:
            lines.append(f"## Package Exports (from `__init__.py`)\n")
            for rel, exports in sorted(init_files):
                if exports:
                    exports_str = ", ".join(f"`{e}`" for e in exports[:15])
                    if len(exports) > 15:
                        exports_str += f" ... +{len(exports)-15} more"
                    lines.append(f"- `{rel}` → {exports_str}")
                else:
                    lines.append(f"- `{rel}` → _(no explicit exports)_")

        if all_exports:
            all_exports_unique = sorted(set(e for e, _, _ in all_exports))
            lines.append(f"\n## `__all__` Definitions ({len(all_exports_unique)} unique)\n")
            for e in all_exports_unique:
                sources = [rel for name, rel, _ in all_exports if name == e]
                src = sources[0] if len(sources) <= 2 else f"{sources[0]} ... +{len(sources)-1}"
                lines.append(f"- `{e}` → exported from `{src}`")

        if top_level_public:
            lines.append(f"\n## Top-Level Public Definitions ({len(top_level_public)})\n")
            lines.append("| Name | Kind | File | Line |")
            lines.append("|------|------|------|------|")
            for name_str, kind, rel, line in sorted(top_level_public, key=lambda x: (x[2], x[0])):
                icon = {"class": "class", "function": "def", "variable": "var", "enum": "enum"}.get(kind, kind)
                lines.append(f"| `{name_str}` | {icon} | `{rel}` | {line} |")
        else:
            lines.append("\n## Top-Level Public Definitions\n_No public top-level definitions found._\n")

        if all_defined:
            lines.append(f"\n---\n**Summary:** {len(init_files)} package(s), {len(all_exports)} `__all__` export(s), {len(top_level_public)} top-level definition(s)")
        else:
            lines.append("\n_No public API surface detected. The project may not expose a library API._")

        return "\n".join(lines)


class _PublicAPIVisitor(cst.CSTVisitor):

    def __init__(self, module: cst.Module):
        self._module = module
        self.all_exports: list[str] = []
        self.init_imports: list[str] = []
        self.public_defs: list[tuple[str, str]] = []
        self.public_lines: dict[str, int] = {}
        self._in_class = False

    def visit_Assign(self, node: cst.Assign) -> bool | None:
        if not self._in_class:
            for target in node.targets:
                if isinstance(target.target, cst.Name):
                    name = target.target.value
                    if name == "__all__":
                        if isinstance(node.value, (cst.List, cst.Tuple)):
                            self.all_exports = []
                            for el in node.value.elements:
                                val = el.value
                                if isinstance(val, cst.SimpleString):
                                    try:
                                        self.all_exports.append(eval(val.value))
                                    except Exception:
                                        pass
            if isinstance(node.value, cst.Name):
                name = node.value.value
                for target in node.targets:
                    if isinstance(target.target, cst.Name):
                        var_name = target.target.value
                        if not var_name.startswith("_"):
                            self.public_defs.append((var_name, "variable"))
                            self.public_lines[var_name] = node.lineno if hasattr(node, 'lineno') else 0

        return True

    def visit_ClassDef(self, node: cst.ClassDef) -> bool | None:
        name = node.name.value
        if not name.startswith("_"):
            self.public_defs.append((name, "class"))
            self.public_lines[name] = node.lineno if hasattr(node, 'lineno') else 0
            self._in_class = True
        return True

    def leave_ClassDef(self, node: cst.ClassDef) -> None:
        self._in_class = False

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool | None:
        if not self._in_class:
            name = node.name.value
            if not name.startswith("_"):
                is_enum = any(
                    name_from_call(dec.decorator) == "enum.unique" or
                    name_from_call(dec.decorator) == "unique"
                    for dec in node.decorators
                )
                kind = "enum" if is_enum else "function"
                self.public_defs.append((name, kind))
                self.public_lines[name] = node.lineno if hasattr(node, 'lineno') else 0
        return True

    def visit_Import(self, node: cst.Import) -> bool | None:
        for imp in node.names:
            name = name_from_call(imp.name)
            asname = imp.asname.name if imp.asname else None
            exported = asname or (name.split(".")[0] if name else None)
            if exported and not exported.startswith("_"):
                self.init_imports.append(exported)
        return True

    def visit_ImportFrom(self, node: cst.ImportFrom) -> bool | None:
        for imp in node.names:
            name = name_from_call(imp.name)
            asname = imp.asname.name if imp.asname else None
            exported = asname or name
            if exported and not exported.startswith("_"):
                self.init_imports.append(exported)
        return True
