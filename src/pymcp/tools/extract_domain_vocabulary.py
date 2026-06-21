import logging
from collections import Counter

from ..analyzer_utils import get_py_files, get_rel_path, is_init_file

logger = logging.getLogger(__name__)

TECHNICAL_TERMS = {
    "request", "response", "handler", "middleware", "decorator",
    "factory", "builder", "singleton", "adapter", "proxy", "facade",
    "observer", "strategy", "command", "iterator", "visitor",
    "controller", "service", "repository", "entity", "model",
    "view", "template", "form", "serializer", "deserializer",
    "manager", "helper", "utils", "util", "common", "base",
    "abstract", "interface", "protocol", "mixin", "trait",
    "config", "configuration", "setting", "registry",
    "exception", "error", "warning",
    "test", "tests", "mock", "fixture", "stub", "fake",
    "app", "application", "module", "package", "plugin",
    "loader", "parser", "reader", "writer", "importer",
    "logger", "log", "logging",
    "input", "output", "io",
    "event", "listener", "dispatcher", "signal",
    "session", "cache", "pool", "connection",
    "client", "server", "endpoint", "route",
    "schema", "type", "types",
    "date", "time", "datetime", "timedelta",
    "path", "url", "uri", "file",
    "dict", "list", "set", "tuple", "map",
    "str", "int", "float", "bool", "any",
    "create", "update", "delete", "get", "find",
    "add", "remove", "set", "reset",
    "validate", "convert", "transform",
    "encode", "decode", "parse",
    "serialize", "deserialize", "dump", "load",
    "init", "new", "call", "main", "run", "start", "stop",
    "version", "metadata",
    "name", "value", "item", "key",
    "node", "edge", "graph", "tree",
    "queue", "stack", "heap",
    "constants", "constant",
    "auth", "permission", "role", "user", "group",
    "admin", "api", "rest", "graphql",
    "crud", "mutation", "query",
}


def register(mcp, manager):

    @mcp.tool(
        name="extract_domain_vocabulary",
        description="Extracts domain-specific vocabulary from the codebase — key entity names, module docstrings, and high-level terms that reveal the problem domain.",
    )
    def extract_domain_vocabulary(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Domain Vocabulary: {entry.alias}\n"]
        project_dir = entry.project_dir
        all_py = get_py_files(project_dir)

        class_terms: Counter = Counter()
        func_terms: Counter = Counter()
        module_docstrings: list[tuple[str, str]] = []
        domain_classes: list[tuple[str, str, int]] = []
        high_level_functions: list[tuple[str, str, str, int]] = []

        for py_file in all_py:
            if "/." in str(py_file) or ".egg-info" in str(py_file):
                continue
            rel = get_rel_path(py_file, project_dir)
            mod_name = rel.replace("/", ".").replace(".py", "").replace(".__init__", "")
            try:
                source = py_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            docstring = _extract_module_docstring(source)
            if docstring:
                module_docstrings.append((mod_name, docstring[:200]))

        for mod in entry.modules:
            for cls in mod.classes:
                parts = _split_camel_case(cls.name)
                for part in parts:
                    lower = part.lower()
                    if len(lower) > 2 and lower not in TECHNICAL_TERMS and not lower.startswith("_"):
                        class_terms[part] += 1

                is_domain = len([b for b in cls.bases if b in TECHNICAL_TERMS]) == 0
                if is_domain and cls.name[0].isupper() and cls.name not in TECHNICAL_TERMS:
                    base_info = f" ({', '.join(cls.bases)})" if cls.bases else ""
                    try:
                        pkg = f"{mod.package}.{cls.name}"
                    except Exception:
                        pkg = cls.name
                    domain_classes.append((cls.name, base_info, len(cls.methods)))

        for func in entry.all_functions:
            if func.is_method:
                continue
            parts = _split_snake_case(func.name)
            for part in parts:
                lower = part.lower()
                if len(lower) > 2 and lower not in TECHNICAL_TERMS and not lower.startswith("_"):
                    func_terms[part] += 1

            if not func.name.startswith("_") and len(func.name) > 3:
                container = ""
                for c in entry.all_classes:
                    if func in c.methods:
                        container = f" (method of `{c.name}`)"
                        break
                high_level_functions.append((func.name, func.signature[:80], container or "", func.start_line))

        if domain_classes:
            lines.append(f"## Key Domain Entities ({len(domain_classes)})\n")
            lines.append("| Entity | Description |")
            lines.append("|--------|-------------|")
            for cls_name, base_info, method_count in sorted(domain_classes, key=lambda x: -x[2])[:25]:
                if base_info:
                    lines.append(f"| `{cls_name}` | Base: {base_info}, {method_count} method(s) |")
                else:
                    lines.append(f"| `{cls_name}` | {method_count} method(s) |")
        else:
            lines.append("## Key Domain Entities\n_No clear domain entities detected._\n")

        if high_level_functions:
            shown_funcs = sorted(high_level_functions, key=lambda x: (x[2], x[0]))[:25]
            lines.append(f"\n## High-Level Functions ({len(high_level_functions)})\n")
            lines.append("| Function | Location |")
            lines.append("|----------|----------|")
            for func_name, sig, container, _ in shown_funcs:
                loc = container if container else ""
                lines.append(f"| `{sig}` | {loc} |")
        else:
            lines.append("\n## High-Level Functions\n_No top-level functions detected._\n")

        if module_docstrings:
            lines.append(f"\n## Module-Level Descriptions ({len(module_docstrings)})\n")
            for mod_name, doc in module_docstrings[:15]:
                one_liner = doc.replace("\n", " ").strip()
                lines.append(f"- **`{mod_name}`**: {one_liner}")
            if len(module_docstrings) > 15:
                lines.append(f"- _... and {len(module_docstrings) - 15} more modules_")

        combined_terms = class_terms + func_terms
        if combined_terms:
            lines.append(f"\n## Frequent Domain Terms\n")
            for term, count in combined_terms.most_common(30):
                lines.append(f"- `{term}` ({count} occurrence(s))")

        if not domain_classes and not high_level_functions and not module_docstrings:
            lines.append("\n_No domain vocabulary could be extracted._")

        lines.append(f"\n---\n**Summary:** {len(domain_classes)} entity(ies), {len(high_level_functions)} function(s), {len(module_docstrings)} module docstring(s), {len(combined_terms)} unique term(s)")
        return "\n".join(lines)


def _split_camel_case(name: str) -> list[str]:
    parts = []
    current = []
    for ch in name:
        if ch.isupper() and current:
            parts.append("".join(current))
            current = [ch]
        else:
            current.append(ch)
    if current:
        parts.append("".join(current))
    return [p for p in parts if len(p) > 1]


def _split_snake_case(name: str) -> list[str]:
    return [p for p in name.split("_") if len(p) > 1]


def _extract_module_docstring(source: str) -> str | None:
    import ast
    try:
        tree = ast.parse(source)
        if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(tree.body[0].value, ast.Constant):
            return tree.body[0].value.value
    except Exception:
        pass
    return None
