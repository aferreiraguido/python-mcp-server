def register(mcp, manager):

    @mcp.tool(
        name="validate_code_reference",
        description="Validates whether a specific class, function, or variable exists in the project. Returns EXISTS / NOT_FOUND with location details.",
    )
    def validate_code_reference(
        name: str,
        symbol: str,
        module: str = "",
        symbol_kind: str = "",
    ) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        results = []

        if not symbol_kind or symbol_kind == "class":
            for mod in entry.modules:
                for c in mod.classes:
                    if c.name == symbol:
                        rel = _rel_path(mod.path, entry.project_dir)
                        results.append(("CLASS", symbol, rel, c.start_line))

        if not symbol_kind or symbol_kind == "function":
            for mod in entry.modules:
                for f in mod.functions:
                    if f.name == symbol:
                        rel = _rel_path(mod.path, entry.project_dir)
                        results.append(("FUNCTION", symbol, rel, f.start_line))
                for c in mod.classes:
                    for m in c.methods:
                        if m.name == symbol:
                            rel = _rel_path(mod.path, entry.project_dir)
                            results.append(("METHOD", f"{c.name}.{symbol}", rel, m.start_line))

        if not symbol_kind or symbol_kind == "variable":
            for mod in entry.modules:
                if symbol in mod.variables:
                    rel = _rel_path(mod.path, entry.project_dir)
                    results.append(("VARIABLE", symbol, rel, 0))

        if module:
            results = [r for r in results if module in r[2]]

        if not results:
            all_names = sorted(set(
                [c.name for c in entry.all_classes]
                + [f.name for f in entry.all_functions]
                + [v for m in entry.modules for v in m.variables]
            ))
            similar = [n for n in all_names if symbol.lower() in n.lower()][:5]
            msg = f"NOT_FOUND - '{symbol}' does not exist in project '{entry.name}'"
            if similar:
                msg += f"\n\nDid you mean: {', '.join(similar)}?"
            return msg

        lines = [f"# Validation: `{symbol}`\n"]
        lines.append(f"**Result:** EXISTS — {len(results)} definition(s) found\n")
        lines.append("| Kind | Name | File | Line |")
        lines.append("|------|------|------|------|")
        for kind, sym_name, fpath, lineno in sorted(results, key=lambda x: (x[2], x[3])):
            lines.append(f"| {kind} | `{sym_name}` | `{fpath}` | {lineno} |")

        return "\n".join(lines)


def _rel_path(path, project_dir):
    try:
        return str(path.relative_to(project_dir))
    except ValueError:
        return str(path)
