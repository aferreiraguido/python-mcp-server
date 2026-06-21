import logging
from collections import defaultdict

import libcst as cst

from ..analyzer_utils import get_py_files, parse_module, get_rel_path, name_from_call

logger = logging.getLogger(__name__)


def register(mcp, manager):

    @mcp.tool(
        name="analyze_error_handling",
        description="Analyzes error handling patterns: custom exception classes, raise statements, try/except blocks across the project.",
    )
    def analyze_error_handling(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Error Handling Analysis: {entry.alias}\n"]
        project_dir = entry.project_dir
        all_py = get_py_files(project_dir)

        custom_exceptions: list[dict] = []
        raise_by_module: dict[str, list[str]] = {}
        try_except_blocks: list[dict] = []
        bare_excepts: list[dict] = []
        exception_hierarchy: dict[str, list[str]] = {}

        for py_file in all_py:
            if "/." in str(py_file) or ".egg-info" in str(py_file):
                continue
            mod = parse_module(py_file)
            if mod is None:
                continue
            rel = get_rel_path(py_file, project_dir)

            visitor = _ErrorVisitor(mod)
            try:
                mod.visit(visitor)
            except Exception as e:
                logger.debug("Visitor error in %s: %s", py_file, e)
                continue

            for exc in visitor.custom_exceptions:
                custom_exceptions.append({
                    "name": exc["name"],
                    "bases": exc["bases"],
                    "file": rel,
                    "line": exc["line"],
                    "methods": exc["methods"],
                })
                exception_hierarchy[exc["name"]] = exc["bases"]

            for exc_name, locations in visitor.raises.items():
                key = f"{rel}: {exc_name}"
                raise_by_module.setdefault(rel, []).append(exc_name)
                for loc in locations:
                    lines_append = None

            for tb in visitor.try_blocks:
                try_except_blocks.append({
                    "file": rel,
                    "line": tb["line"],
                    "excepts": tb["excepts"],
                    "has_else": tb["has_else"],
                    "has_finally": tb["has_finally"],
                })

            for be in visitor.bare_excepts:
                try_except_blocks.append({
                    "file": rel,
                    "line": be,
                    "excepts": ["**bare except**"],
                    "has_else": False,
                    "has_finally": False,
                })
                bare_excepts.append({"file": rel, "line": be})

        if custom_exceptions:
            lines.append(f"## Custom Exception Classes ({len(custom_exceptions)})\n")
            lines.append("| Exception | Inherits From | Location |")
            lines.append("|-----------|---------------|----------|")
            for exc in sorted(custom_exceptions, key=lambda x: x["name"]):
                bases = ", ".join(exc["bases"]) if exc["bases"] else "Exception"
                methods_info = f" ({len(exc['methods'])} methods)" if exc["methods"] else ""
                lines.append(f"| `{exc['name']}` | {bases} | `{exc['file']}:{exc['line']}`{methods_info}")

            lines.append("\n### Exception Hierarchy\n")
            for exc in sorted(custom_exceptions, key=lambda x: x["name"]):
                indent = "  "
                bases_str = ", ".join(exc["bases"]) if exc["bases"] else "Exception"
                lines.append(f"- `{exc['name']}` ← {bases_str}")
        else:
            lines.append("## Custom Exception Classes\n_No custom exception classes found._\n")

        raise_counts: dict[str, int] = {}
        if raise_by_module:
            raise_counts = defaultdict(int)
            for rel, exc_names in raise_by_module.items():
                for exc_name in exc_names:
                    raise_counts[exc_name] += 1

            lines.append(f"\n## Raise Statements (by exception type)\n")
            for exc_name in sorted(raise_counts.keys()):
                lines.append(f"- `{exc_name}` raised {raise_counts[exc_name]} time(s)")
        else:
            lines.append("\n## Raise Statements\n_No raise statements detected._\n")

        if try_except_blocks:
            exceptions_caught = defaultdict(int)
            for tb in try_except_blocks:
                for exc_name in tb["excepts"]:
                    exceptions_caught[exc_name] += 1

            lines.append(f"\n## Try/Except Blocks ({len(try_except_blocks)})\n")
            lines.append("| File | Line | Caught Exceptions | Else | Finally |")
            lines.append("|------|------|-------------------|------|---------|")
            for tb in sorted(try_except_blocks, key=lambda x: (x["file"], x["line"]))[:30]:
                excs = ", ".join(tb["excepts"][:3])
                if len(tb["excepts"]) > 3:
                    excs += f" ... +{len(tb['excepts'])-3}"
                else_str = "Yes" if tb["has_else"] else ""
                fin_str = "Yes" if tb["has_finally"] else ""
                lines.append(f"| `{tb['file']}` | {tb['line']} | `{excs}` | {else_str} | {fin_str} |")

            if len(try_except_blocks) > 30:
                lines.append(f"\n_... and {len(try_except_blocks) - 30} more try/except blocks_")

            if exceptions_caught:
                lines.append(f"\n### Exceptions Caught (across project)\n")
                for exc_name in sorted(exceptions_caught.keys()):
                    lines.append(f"- `{exc_name}` → caught {exceptions_caught[exc_name]} time(s)")

        if bare_excepts:
            lines.append(f"\n### ⚠️ Bare `except:` Blocks ({len(bare_excepts)})\n")
            for be in bare_excepts:
                lines.append(f"- `{be['file']}:{be['line']}`")

        lines.append(f"\n---\n**Summary:** {len(custom_exceptions)} custom exception(s), {sum(raise_counts.values())} raise(s), {len(try_except_blocks)} try/except block(s), {len(bare_excepts)} bare except(s)")
        return "\n".join(lines)


class _ErrorVisitor(cst.CSTVisitor):

    def __init__(self, module: cst.Module):
        self._module = module
        self.custom_exceptions: list[dict] = []
        self.raises: dict[str, list[int]] = {}
        self.try_blocks: list[dict] = []
        self.bare_excepts: list[int] = []

    def visit_ClassDef(self, node: cst.ClassDef) -> bool | None:
        for base in node.bases:
            base_name = name_from_call(base.value)
            if base_name and ("Exception" in base_name or "Error" in base_name or
                              "Warning" in base_name or "BaseException" in base_name):
                methods = []
                for stmt in node.body.body:
                    if isinstance(stmt, cst.FunctionDef):
                        methods.append(stmt.name.value)
                self.custom_exceptions.append({
                    "name": node.name.value,
                    "bases": [base_name],
                    "line": node.lineno if hasattr(node, 'lineno') else 0,
                    "methods": methods,
                })
                break
        return True

    def visit_Raise(self, node: cst.Raise) -> bool | None:
        exc = node.exc
        if exc is None:
            return True
        if isinstance(exc, cst.Call):
            exc_name = name_from_call(exc.func)
        elif isinstance(exc, cst.Name):
            exc_name = exc.value
        elif isinstance(exc, cst.Attribute):
            exc_name = name_from_call(exc)
        else:
            exc_name = None

        if exc_name and not exc_name.startswith("_"):
            self.raises.setdefault(exc_name, []).append(exc.lineno if hasattr(exc, 'lineno') else 0)
        return True

    def visit_Try(self, node: cst.Try) -> bool | None:
        excepts = []
        for handler in node.handlers:
            if handler.type is None:
                self.bare_excepts.append(handler.lineno if hasattr(handler, 'lineno') else 0)
                excepts.append("(bare)")
            else:
                exc_type = name_from_call(handler.type)
                if exc_type:
                    excepts.append(exc_type)

        self.try_blocks.append({
            "line": node.lineno if hasattr(node, 'lineno') else 0,
            "excepts": excepts,
            "has_else": node.else_body is not None and bool(node.else_body.body),
            "has_finally": node.finalbody is not None and bool(node.finalbody.body),
        })
        return True
