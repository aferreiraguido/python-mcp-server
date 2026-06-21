import logging

import libcst as cst

from ..analyzer_utils import get_py_files, parse_module, get_rel_path, name_from_call

logger = logging.getLogger(__name__)

# Patterns that indicate side effects in function bodies
_FILE_IO_NAMES = {
    "open", "io.open", "os.open",
    "Path", "Pathlib.Path",
    "read_text", "write_text", "read_bytes", "write_bytes",
    "open_file", "gzip.open", "bz2.open", "lzma.open",
    "shutil.copy", "shutil.move", "shutil.rmtree",
    "os.remove", "os.unlink", "os.rename", "os.mkdir", "os.makedirs",
    "tempfile", "mkstemp", "mkdtemp", "NamedTemporaryFile",
    "filecmp",
}

_NETWORK_NAMES = {
    "requests", "httpx", "urllib", "urllib2", "urllib3",
    "aiohttp", "curl", "urlopen",
    "websockets", "websocket",
    "socket", "socketserver",
    "smtplib", "poplib", "imap",
    "ftp", "ftplib",
    "http.client", "http.server",
    "send_request", "get_response",
    "grpc", "stomp",
    "amqp", "pika",
    "kafka",
}

_DB_NAMES = {
    "sqlalchemy", "django.db", "psycopg", "psycopg2",
    "MySQLdb", "pymysql", "mysql",
    "sqlite3", "sqlite",
    "cursor", "execute", "executemany",
    "session.query", "session.add", "session.commit",
    "session.rollback", "session.execute",
    "db.session", "transaction",
    "mongodb", "pymongo", "motor",
    "redis", "aioredis",
    "create_engine", "engine.execute",
    "connection.execute", "conn.execute",
    "Model.save", "Model.create", "Model.objects",
    "bulk_create", "bulk_update",
}

_LOG_NAMES = {
    "print", "logging", "logger",
    "log", "log.debug", "log.info", "log.warning",
    "log.error", "log.critical",
    "logging.debug", "logging.info", "logging.warning",
    "logging.error", "logging.critical",
    "console.log", "console.error",
    "warnings.warn",
}

_DANGEROUS_MUTATION_NAMES = {
    "setattr", "delattr", "globals", "locals",
}

SIDE_EFFECT_CATEGORIES = {
    "FILE_IO": _FILE_IO_NAMES,
    "NETWORK": _NETWORK_NAMES,
    "DB": _DB_NAMES,
    "LOG": _LOG_NAMES,
}


def register(mcp, manager):

    @mcp.tool(
        name="list_side_effects",
        description="Classifies functions by side effects: file I/O, network, DB, logging, and mutation. Pure functions are also identified.",
    )
    def list_side_effects(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Side Effects Analysis: {entry.alias}\n"]

        all_py = get_py_files(entry.project_dir)
        function_effects: dict[str, set[str]] = {}
        function_info: dict[str, dict] = {}

        for py_file in all_py:
            if "/." in str(py_file) or ".egg-info" in str(py_file):
                continue
            mod = parse_module(py_file)
            if mod is None:
                continue
            rel = get_rel_path(py_file, entry.project_dir)

            visitor = _SideEffectVisitor(mod)
            try:
                mod.visit(visitor)
            except Exception as e:
                logger.debug("Visitor error in %s: %s", py_file, e)
                continue

            for func_name, effects in visitor.function_effects.items():
                qualified = f"{rel}:{func_name}"
                function_effects[qualified] = effects
                function_info[qualified] = {
                    "name": func_name,
                    "file": rel,
                    "line": visitor.function_lines.get(func_name, 0),
                }

        if not function_effects:
            lines.append("\n_No functions with side effects detected._")
            return "\n".join(lines)

        pure_funcs = [
            (k, v) for k, v in function_info.items()
            if not function_effects.get(k)
        ]
        impure_funcs = [
            (k, v) for k, v in function_info.items()
            if function_effects.get(k)
        ]

        if impure_funcs:
            by_category: dict[str, list] = {}
            for qname, info in impure_funcs:
                effects = function_effects.get(qname, set())
                for cat in effects:
                    if cat not in by_category:
                        by_category[cat] = []
                    by_category[cat].append(info)

            for cat in ["FILE_IO", "NETWORK", "DB", "LOG", "MUTATION"]:
                if cat in by_category:
                    entries = sorted(by_category[cat], key=lambda x: x["name"])
                    lines.append(f"### {cat} ({len(entries)} functions)\n")
                    for e in entries:
                        effects = function_effects.get(f"{e['file']}:{e['name']}", set())
                        details = ""
                        if len(effects) > 1:
                            others = [c for c in effects if c != cat]
                            details = f" [also: {', '.join(others)}]"
                        lines.append(f"- `{e['name']}` in `{e['file']}:{e['line']}`{details}")

        if pure_funcs:
            shown = sorted(pure_funcs, key=lambda x: x[1]["name"])[:30]
            lines.append(f"\n### PURE (no side effects detected) ({len(pure_funcs)} functions)\n")
            if len(pure_funcs) > 30:
                lines.append(f"_Showing 30 of {len(pure_funcs)}_")
            for qname, info in shown:
                lines.append(f"- `{info['name']}` in `{info['file']}:{info['line']}`")

        lines.append(f"\n---\n**Summary:** {len(impure_funcs)} impure, {len(pure_funcs)} pure function(s) analyzed")
        return "\n".join(lines)


class _SideEffectVisitor(cst.CSTVisitor):

    def __init__(self, module: cst.Module):
        self._module = module
        self.function_effects: dict[str, set[str]] = {}
        self.function_lines: dict[str, int] = {}
        self._current_function: str | None = None

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool | None:
        name = node.name.value
        self._current_function = name
        self.function_lines[name] = getattr(node, 'lineno', 0)
        self.function_effects[name] = set()
        return True

    def leave_FunctionDef(self, node: cst.FunctionDef) -> None:
        self._current_function = None

    def visit_Call(self, node: cst.Call) -> bool | None:
        if self._current_function is None:
            return True
        func_name = name_from_call(node.func)
        if func_name is None:
            return True

        self._check_effect(func_name)

        if isinstance(node.func, cst.Attribute):
            attr_name = node.func.attr.value
            self._check_effect(attr_name)
            obj = name_from_call(node.func.value)
            if obj:
                self._check_effect(f"{obj}.{attr_name}")

        return True

    def _check_effect(self, name: str) -> None:
        if self._current_function is None:
            return
        effects = self.function_effects.setdefault(self._current_function, set())

        if name in _DANGEROUS_MUTATION_NAMES:
            effects.add("MUTATION")

        for cat, names in SIDE_EFFECT_CATEGORIES.items():
            if name in names:
                effects.add(cat)
                break

        parts = name.split(".")
        if len(parts) >= 2:
            base = parts[0]
            method = parts[-1]
            for cat, names in SIDE_EFFECT_CATEGORIES.items():
                if base in names or method in names:
                    effects.add(cat)
                    break
