import logging
from collections import defaultdict

import libcst as cst

from ..analyzer_utils import get_py_files, parse_module, get_rel_path, name_from_call

logger = logging.getLogger(__name__)

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def register(mcp, manager):

    @mcp.tool(
        name="list_api_endpoints",
        description="Lists all API route/endpoint definitions (FastAPI, Flask, Starlette) including HTTP methods, paths, and handler functions.",
    )
    def list_api_endpoints(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# API Endpoints: {entry.alias}\n"]
        project_dir = entry.project_dir
        all_py = get_py_files(project_dir)

        fastapi_routes = []
        flask_routes = []
        starlette_routes = []
        django_urls = []
        router_map = {}

        for py_file in all_py:
            if "/." in str(py_file) or ".egg-info" in str(py_file):
                continue
            mod = parse_module(py_file)
            if mod is None:
                continue
            rel = get_rel_path(py_file, project_dir)

            visitor = _EndpointVisitor(mod)
            try:
                mod.visit(visitor)
            except Exception as e:
                logger.debug("Visitor error in %s: %s", py_file, e)
                continue

            router_map.update(visitor.router_vars)

            for route in visitor.fastapi_routes:
                fastapi_routes.append((rel, route))
            for route in visitor.flask_routes:
                flask_routes.append((rel, route))
            for route in visitor.starlette_routes:
                starlette_routes.append((rel, route))
            for url in visitor.django_urls:
                django_urls.append((rel, url))

        if fastapi_routes:
            lines.append(f"## FastAPI/Starlette Endpoints ({len(fastapi_routes)})\n")
            lines.append("| Path | Methods | Handler | Source |")
            lines.append("|------|---------|---------|--------|")
            for rel, r in sorted(fastapi_routes, key=lambda x: (x[1][0], x[1][1])):
                path, methods, handler = r
                methods_str = ", ".join(sorted(methods)) if methods else "GET"
                lines.append(f"| `{path}` | {methods_str} | `{handler}` | {rel} |")

        if flask_routes:
            lines.append(f"\n## Flask Endpoints ({len(flask_routes)})\n")
            lines.append("| Path | Methods | Handler | Source |")
            lines.append("|------|---------|---------|--------|")
            for rel, r in sorted(flask_routes, key=lambda x: (x[1][0], x[1][1])):
                path, methods, handler = r
                methods_str = ", ".join(sorted(methods)) if methods else "GET"
                lines.append(f"| `{path}` | {methods_str} | `{handler}` | {rel} |")

        if starlette_routes:
            lines.append(f"\n## Starlette Routes ({len(starlette_routes)})\n")
            lines.append("| Path | Methods | Handler | Source |")
            lines.append("|------|---------|---------|--------|")
            for rel, r in sorted(starlette_routes, key=lambda x: (x[1][0], x[1][1])):
                path, methods, handler = r
                methods_str = ", ".join(sorted(methods)) if methods else "GET"
                lines.append(f"| `{path}` | {methods_str} | `{handler}` | {rel} |")

        if django_urls:
            lines.append(f"\n## Django URL Patterns ({len(django_urls)})\n")
            lines.append("| Pattern | View | Source |")
            lines.append("|---------|------|--------|")
            for rel, u in sorted(django_urls, key=lambda x: x[1][0]):
                pattern, view = u
                lines.append(f"| `{pattern}` | `{view}` | {rel} |")

        total = len(fastapi_routes) + len(flask_routes) + len(starlette_routes) + len(django_urls)
        if total == 0:
            lines.append("\n_No API endpoints detected._")

        lines.append(f"\n---\n**Total:** {total} endpoint(s) across {len(fastapi_routes)} FastAPI, {len(flask_routes)} Flask, {len(starlette_routes)} Starlette, {len(django_urls)} Django")
        return "\n".join(lines)


FASTAPI_APP_NAMES = {"FastAPI", "fastapi", "app", "application", "api"}
FLASK_APP_NAMES = {"Flask", "flask", "app", "application"}
STARLETTE_APP_NAMES = {"Starlette", "starlette", "app", "application"}
ROUTER_NAMES = {"APIRouter", "router", "Router", "Blueprint", "blueprint"}


class _EndpointVisitor(cst.CSTVisitor):

    def __init__(self, module: cst.Module):
        self._module = module
        self.fastapi_routes: list[tuple[str, list[str], str]] = []
        self.flask_routes: list[tuple[str, list[str], str]] = []
        self.starlette_routes: list[tuple[str, list[str], str]] = []
        self.django_urls: list[tuple[str, str]] = []
        self.router_vars: dict[str, str] = {}
        self._app_vars: set[str] = set()
        self._router_vars: set[str] = set()

    def visit_Assign(self, node: cst.Assign) -> bool | None:
        val = node.value
        if isinstance(val, cst.Call):
            name = name_from_call(val.func)
            for target in node.targets:
                if isinstance(target.target, cst.Name):
                    var = target.target.value
                    if name and ("FastAPI" in name or name == "fastapi" or
                                 name == "Flask" or name.startswith("Starlette")):
                        self._app_vars.add(var)
                    elif name and ("APIRouter" in name or name == "router" or
                                   name == "Router" or "Blueprint" in name):
                        self._router_vars.add(var)
                        self.router_vars[var] = name
        return True

    def visit_AnnAssign(self, node: cst.AnnAssign) -> bool | None:
        val = node.value
        if isinstance(val, cst.Call):
            name = name_from_call(val.func)
            if isinstance(node.target, cst.Name):
                var = node.target.value
                if name and ("FastAPI" in name or name == "fastapi" or
                             name == "Flask" or name.startswith("Starlette")):
                    self._app_vars.add(var)
                elif name and ("APIRouter" in name or name == "router" or
                               name == "Router" or "Blueprint" in name):
                    self._router_vars.add(var)
                    self.router_vars[var] = name
        return True

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool | None:
        self._check_decorators(node)
        return True

    def _check_decorators(self, node: cst.FunctionDef) -> None:
        for dec in node.decorators:
            dec_expr = dec.decorator
            if isinstance(dec_expr, cst.Attribute):
                owner = name_from_call(dec_expr.value)
                method = dec_expr.attr.value

                if isinstance(dec_expr.value, cst.Call):
                    owner = name_from_call(dec_expr.value.func)

                if not owner:
                    continue

                if method in HTTP_METHODS or method == "route":
                    handler = node.name.value
                    path, methods = _extract_route_params(dec_expr, method)

                    base = owner.split(".")[0] if "." in owner else owner
                    if base in self._app_vars and (method in HTTP_METHODS or method == "route"):
                        if method in HTTP_METHODS:
                            self.fastapi_routes.append((path or "/", [method.upper()], handler))
                        else:
                            self.flask_routes.append((path or "/", methods, handler))
                    elif base in self._router_vars and method in HTTP_METHODS:
                        self.fastapi_routes.append((path or "/", [method.upper()], handler))
                    elif method in HTTP_METHODS:
                        self.fastapi_routes.append((path or "/", [method.upper()], handler))

                if method in ("add_route", "add_api_route"):
                    handler = node.name.value
                    path, _ = _extract_route_params(dec_expr, method)
                    self.starlette_routes.append((path or "/", ["GET"], handler))

            elif isinstance(dec_expr, cst.Call):
                func_name = name_from_call(dec_expr.func)
                if not func_name:
                    continue
                parts = func_name.split(".")
                if len(parts) >= 2 and parts[-1] == "route" and parts[0] in self._app_vars:
                    handler = node.name.value
                    path = _extract_string_arg(dec_expr, 0) or "/"
                    methods = ["GET"]
                    for kw in dec_expr.args:
                        if isinstance(kw, cst.Arg) and kw.keyword and kw.keyword.value == "methods":
                            if isinstance(kw.value, (cst.List, cst.Tuple)):
                                methods = [
                                    _extract_string_const(e.value)
                                    for e in kw.value.elements
                                ]
                    self.flask_routes.append((path, methods, handler))

    def visit_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> bool | None:
        for stmt in node.body:
            if isinstance(stmt, cst.Expr) and isinstance(stmt.value, cst.Call):
                call = stmt.value
                func_name = name_from_call(call.func)
                if func_name and func_name.startswith("path") and call.args:
                    first_arg = _extract_string_arg(call, 0)
                    if first_arg:
                        second_arg = _extract_name_arg(call, 1)
                        if second_arg:
                            self.django_urls.append((first_arg, second_arg))
        return True


def _extract_route_params(attr_node, method: str):
    path = None
    methods = ["GET"]

    if isinstance(attr_node, cst.Attribute) and isinstance(attr_node.value, cst.Call):
        outer_call = attr_node.value
        if outer_call.args:
            path = _extract_string_arg(outer_call, 0)
        for kw in outer_call.args:
            if isinstance(kw, cst.Arg) and kw.keyword and kw.keyword.value == "methods":
                if isinstance(kw.value, (cst.List, cst.Tuple)):
                    methods = [
                        _extract_string_const(e.value)
                        for e in kw.value.elements
                    ]

    if path is None:
        path = "/"

    if method == "route":
        return path, methods
    return path, [method.upper()]


def _extract_string_arg(call: cst.Call, pos: int) -> str | None:
    if pos < len(call.args):
        arg = call.args[pos]
        return _extract_string_const(arg.value)
    return None


def _extract_name_arg(call: cst.Call, pos: int) -> str | None:
    if pos < len(call.args):
        arg = call.args[pos]
        if isinstance(arg.value, cst.Name):
            return arg.value.value
        if isinstance(arg.value, cst.Attribute):
            return name_from_call(arg.value)
        if isinstance(arg.value, cst.Call):
            return name_from_call(arg.value.func)
    return None


def _extract_string_const(node) -> str | None:
    if isinstance(node, cst.SimpleString):
        try:
            return eval(node.value)
        except Exception:
            return node.value
    if isinstance(node, cst.ConcatenatedString):
        parts = []
        for child in (node.left, node.right):
            if isinstance(child, cst.SimpleString):
                try:
                    parts.append(eval(child.value))
                except Exception:
                    parts.append(str(child.value))
        return "".join(parts) if parts else None
    if isinstance(node, cst.Name):
        return node.value
    return None
