import logging
from pathlib import Path

import libcst as cst

from ..analyzer_utils import get_py_files, parse_module, get_rel_path, name_from_call

logger = logging.getLogger(__name__)

WEB_APP_CLASSES = {
    "FastAPI", "Flask", "Starlette", "Sanic", "Bottle", "Falcon",
    "CherryPy", "Tornado", "aiohttp.web.Application", "Quart",
    "Responder", "Hug", "Pyramid", "Dash",
}

CLI_APP_CLASSES = {
    "Typer", "Click", "App", "Console",
}


def register(mcp, manager):

    @mcp.tool(
        name="find_entry_points",
        description="Finds where the program starts execution: main blocks, CLI entry points, web app objects, and async runners.",
    )
    def find_entry_points(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Entry Points: {entry.alias}\n"]
        project_dir = entry.project_dir
        all_py = get_py_files(project_dir)

        scripts_section = _find_console_scripts(project_dir)
        if scripts_section:
            lines.append("## Console Scripts (pyproject.toml/setup.py)\n")
            for script_name, target in scripts_section:
                lines.append(f"- `{script_name}` → `{target}`")

        main_blocks = []
        web_apps = []
        async_runners = []
        typer_apps = []
        module_exec = []

        for py_file in all_py:
            if "/." in str(py_file) or ".egg-info" in str(py_file):
                continue
            mod = parse_module(py_file)
            if mod is None:
                continue
            rel = get_rel_path(py_file, project_dir)

            visitor = _EntryPointVisitor(mod)
            try:
                mod.visit(visitor)
            except Exception as e:
                logger.debug("Visitor error in %s: %s", py_file, e)
                continue

            if visitor.found_main:
                for m in visitor.found_main:
                    main_blocks.append((rel, m))
            if visitor.found_web_apps:
                for wa in visitor.found_web_apps:
                    web_apps.append((rel, wa))
            if visitor.found_async_run:
                for ar in visitor.found_async_run:
                    async_runners.append((rel, ar))
            if visitor.found_typer:
                for ta in visitor.found_typer:
                    typer_apps.append((rel, ta))
            if visitor.found_module_exec:
                for me in visitor.found_module_exec:
                    module_exec.append((rel, me))

        if main_blocks:
            lines.append(f"\n## `if __name__ == '__main__'` Blocks ({len(main_blocks)})\n")
            for rel, call_name in sorted(main_blocks):
                line_info = f" (line {call_name[1]})" if call_name[1] else ""
                lines.append(f"- `{call_name[0]}` called in `{rel}`{line_info}")

        if web_apps:
            lines.append(f"\n## Web Application Objects ({len(web_apps)})\n")
            for rel, wa in sorted(web_apps):
                app_name, class_name, line_no = wa
                lines.append(f"- `{app_name}` = `{class_name}()` in `{rel}` (line {line_no})")

        if async_runners:
            lines.append(f"\n## Async Runners ({len(async_runners)})\n")
            for rel, ar in sorted(async_runners):
                coro_name, line_no = ar
                lines.append(f"- `asyncio.run({coro_name})` in `{rel}` (line {line_no})")

        if typer_apps:
            lines.append(f"\n## CLI Applications ({len(typer_apps)})\n")
            for rel, ta in sorted(typer_apps):
                app_name, class_name, line_no = ta
                lines.append(f"- `{app_name}` = `{class_name}()` in `{rel}` (line {line_no})")

        if module_exec:
            lines.append(f"\n## Module-level Execution ({len(module_exec)})\n")
            for rel, call_name in sorted(module_exec):
                lines.append(f"- `{call_name}()` in `{rel}`")

        total = len(main_blocks) + len(web_apps) + len(async_runners) + len(typer_apps)
        if total == 0 and not scripts_section:
            lines.append("\n_No explicit entry points detected._")
            if module_exec:
                lines.append("\n_However, module-level execution was found (see above)._")

        lines.append(f"\n---\n**Total:** {total} entry point(s), {len(scripts_section)} console script(s)")
        return "\n".join(lines)


def _find_console_scripts(project_dir: Path):
    results = []

    pyproject = project_dir / "pyproject.toml"
    if pyproject.exists():
        try:
            import tomllib
        except ImportError:
            try:
                import tomli as tomllib
            except ImportError:
                tomllib = None
        if tomllib:
            try:
                with open(pyproject, "rb") as f:
                    data = tomllib.load(f)
                scripts = data.get("project", {}).get("scripts", {})
                if isinstance(scripts, dict):
                    for k, v in scripts.items():
                        results.append((k, v))
                poetry_scripts = data.get("tool", {}).get("poetry", {}).get("scripts", {})
                if isinstance(poetry_scripts, dict):
                    for k, v in poetry_scripts.items():
                        results.append((k, v))
            except Exception:
                pass

    setup_cfg = project_dir / "setup.cfg"
    if setup_cfg.exists() and not results:
        import configparser
        try:
            cfg = configparser.ConfigParser()
            cfg.read(setup_cfg)
            if cfg.has_section("options.entry_points"):
                for k, v in cfg.items("options.entry_points"):
                    if "=" in v:
                        results.append((k, v.strip()))
        except Exception:
            pass

    return results


class _EntryPointVisitor(cst.CSTVisitor):

    def __init__(self, module: cst.Module):
        self._module = module
        self.found_main: list[tuple[str, int | None]] = []
        self.found_web_apps: list[tuple[str, str, int]] = []
        self.found_async_run: list[tuple[str, int]] = []
        self.found_typer: list[tuple[str, str, int]] = []
        self.found_module_exec: list[str] = []

    def visit_If(self, node: cst.If) -> bool | None:
        test = node.test
        if isinstance(test, cst.Comparison):
            left = test.left
            comparators = test.comparators
            ops = test.ops
            is_name_check = (
                isinstance(left, cst.Name) and left.value == "__name__"
                and len(comparators) == 1 and len(ops) == 1
                and isinstance(ops[0], cst.Equal)
                and isinstance(comparators[0], cst.SimpleString)
                and comparators[0].value in ("'__main__'", '"__main__"')
            )
            if is_name_check:
                body = node.body
                called = []
                for stmt in body.body:
                    if isinstance(stmt, cst.SimpleStatementLine):
                        for s in stmt.body:
                            if isinstance(s, cst.Expr) and isinstance(s.value, cst.Call):
                                name = name_from_call(s.value.func)
                                if name:
                                    called.append((name, getattr(s.value.func, 'lineno', 0)))
                            elif isinstance(s, cst.Expr) and isinstance(s.value, cst.Name):
                                called.append((s.value.value, getattr(s.value, 'lineno', 0)))
                for call_name, line_no in called:
                    self.found_main.append((call_name, line_no))
        return False

    def visit_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> bool | None:
        for stmt in node.body:
            if isinstance(stmt, cst.Expr) and isinstance(stmt.value, cst.Call):
                self._check_call(stmt.value)
        return True

    def _check_call(self, call: cst.Call) -> None:
        func = call.func
        if isinstance(func, cst.Attribute):
            if isinstance(func.value, cst.Call):
                inner_func = name_from_call(func.value.func)
                attr_name = func.attr.value
                if attr_name == "run" and inner_func == "asyncio":
                    arg_name = _get_first_arg_name(call)
                    if arg_name:
                        self.found_async_run.append((arg_name, getattr(call, 'lineno', 0)))
                    return

            full_name = name_from_call(func)
            if full_name and full_name.startswith("asyncio.run"):
                arg_name = _get_first_arg_name(call)
                if arg_name:
                    self.found_async_run.append((arg_name, getattr(call, 'lineno', 0)))
                return

        if isinstance(func, cst.Call):
            inner_func_name = name_from_call(func.func)
            if inner_func_name in WEB_APP_CLASSES:
                var_name = _get_assigned_var(call)
                if var_name:
                    self.found_web_apps.append((var_name, inner_func_name, getattr(call, 'lineno', 0)))
            elif inner_func_name in CLI_APP_CLASSES:
                var_name = _get_assigned_var(call)
                if var_name:
                    self.found_typer.append((var_name, inner_func_name, getattr(call, 'lineno', 0)))
            return

        func_name = name_from_call(func)
        if func_name and func_name not in ("print", "logging", "logger"):
            if _is_top_level_call(call, self._module) and func_name and "." not in func_name:
                self.found_module_exec.append(func_name)

    def visit_AnnAssign(self, node: cst.AnnAssign) -> bool | None:
        val = node.value
        if isinstance(val, cst.Call):
            inner_name = name_from_call(val.func)
            if inner_name in WEB_APP_CLASSES:
                if isinstance(node.target, cst.Name):
                    self.found_web_apps.append((node.target.value, inner_name, getattr(val, 'lineno', 0)))
            elif inner_name in CLI_APP_CLASSES:
                if isinstance(node.target, cst.Name):
                    self.found_typer.append((node.target.value, inner_name, getattr(val, 'lineno', 0)))
        return True

    def visit_Assign(self, node: cst.Assign) -> bool | None:
        val = node.value
        if isinstance(val, cst.Call):
            inner_name = name_from_call(val.func)
            if inner_name in WEB_APP_CLASSES:
                for target in node.targets:
                    if isinstance(target.target, cst.Name):
                        self.found_web_apps.append((target.target.value, inner_name, getattr(val, 'lineno', 0)))
            elif inner_name in CLI_APP_CLASSES:
                for target in node.targets:
                    if isinstance(target.target, cst.Name):
                        self.found_typer.append((target.target.value, inner_name, getattr(val, 'lineno', 0)))
        return True


def _get_first_arg_name(call: cst.Call) -> str | None:
    if not call.args:
        return None
    first = call.args[0]
    if isinstance(first.value, cst.Name):
        return first.value.value
    if isinstance(first.value, cst.Call):
        return name_from_call(first.value.func)
    if isinstance(first.value, cst.await_Call):
        return name_from_call(first.value.func)
    return None


def _get_assigned_var(call: cst.Call) -> str | None:
    return None


def _is_top_level_call(call: cst.Call, module: cst.Module) -> bool:
    for stmt in module.body:
        if isinstance(stmt, cst.SimpleStatementLine):
            for s in stmt.body:
                if s is call:
                    return True
    return False
