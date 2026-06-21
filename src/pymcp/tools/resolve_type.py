def register(mcp, manager):

    @mcp.tool(
        name="resolve_type",
        description="Resolves a type name to its definition across a loaded Python project, tracing imports.",
    )
    def resolve_type(name: str, type_name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Type Resolution: `{type_name}`\n"]

        # 1. Check local definitions (classes, functions, enums)
        local_defs = []
        for mod in entry.modules:
            for c in mod.classes:
                if c.name == type_name:
                    rel = _rel_path(mod.path, entry.project_dir)
                    local_defs.append(("Class", type_name, mod.package, rel, c.start_line))
            for f in mod.functions:
                if f.name == type_name:
                    rel = _rel_path(mod.path, entry.project_dir)
                    local_defs.append(("Function", type_name, mod.package, rel, f.start_line))
            if type_name in mod.variables:
                rel = _rel_path(mod.path, entry.project_dir)
                local_defs.append(("Variable", type_name, mod.package, rel, 0))

        if local_defs:
            lines.append("## Local Definition\n")
            lines.append("| Kind | Name | Module | File | Line |")
            lines.append("|------|------|--------|------|------|")
            for kind, tname, pkg, fpath, lineno in local_defs:
                lines.append(f"| {kind} | `{tname}` | `{pkg}` | `{fpath}` | {lineno} |")
            lines.append("")

        # 2. Trace imports
        imports_found = []
        for mod in entry.modules:
            for imp in mod.imports:
                for imp_name, alias in imp.names:
                    if imp_name == type_name or alias == type_name:
                        if imp.is_from_import:
                            imports_found.append((mod.package, f"from {imp.module} import {imp_name}"))
                        else:
                            imports_found.append((mod.package, f"import {imp_name}"))
                    elif imp.is_from_import and imp.module and imp.module.endswith(f".{type_name}"):
                        imports_found.append((mod.package, f"from {imp.module} import ..."))
                    elif not imp.is_from_import and "." in imp_name:
                        parts = imp_name.split(".")
                        if type_name in parts:
                            imports_found.append((mod.package, f"import {imp_name}"))

        if imports_found:
            lines.append(f"## Imported References ({len(imports_found)})\n")
            lines.append("| Module | Import Statement |")
            lines.append("|--------|-----------------|")
            for mod_pkg, imp_stmt in sorted(imports_found):
                lines.append(f"| `{mod_pkg}` | `{imp_stmt}` |")
            lines.append("")

        # 3. Check Python builtins
        builtins = _BUILTIN_TYPES
        if type_name in builtins:
            lines.append(f"## Builtin\n`{type_name}` is a Python builtin type.\n")

        if not local_defs and not imports_found and type_name not in builtins:
            lines.append("_No definition or import found in this project._\n")
            all_names = sorted(set(
                [c.name for c in entry.all_classes]
                + [f.name for f in entry.all_functions]
            ))
            similar = [n for n in all_names if type_name.lower() in n.lower()][:8]
            if similar:
                lines.append(f"Similar names in project: {', '.join(similar)}")

        return "\n".join(lines)


def _rel_path(path, project_dir):
    try:
        return str(path.relative_to(project_dir))
    except ValueError:
        return str(path)


_BUILTIN_TYPES = {
    "int", "float", "str", "bool", "bytes", "bytearray",
    "list", "tuple", "set", "frozenset", "dict",
    "None", "NoneType", "type", "object",
    "Exception", "BaseException", "ValueError", "TypeError",
    "KeyError", "IndexError", "AttributeError", "RuntimeError",
    "StopIteration", "GeneratorExit",
    "range", "slice", "map", "filter", "zip", "enumerate",
    "reversed", "sorted", "iter", "next",
    "property", "staticmethod", "classmethod",
    "super", "isinstance", "callable", "hasattr", "getattr", "setattr",
    "open", "print", "input", "len", "abs", "max", "min", "sum",
    "any", "all", "ord", "chr",
    "__import__", "compile", "eval", "exec",
    "memoryview", "complex",
    "IO", "BinaryIO", "TextIO",
    "Optional", "Union", "List", "Dict", "Tuple", "Set", "FrozenSet",
    "Type", "Callable", "Iterable", "Iterator", "Sequence",
    "Mapping", "MutableMapping", "Any", "NoReturn",
    "Generator", "AsyncGenerator", "Awaitable",
    "Coroutine", "AsyncIterable", "AsyncIterator",
    "Pattern", "Match",
}
