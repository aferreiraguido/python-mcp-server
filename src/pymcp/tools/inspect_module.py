def register(mcp, manager):

    @mcp.tool(
        name="inspect_module",
        description="Deep-dives into a specific module: docstring, variables, functions, classes, and imports.",
    )
    def inspect_module(name: str, module_name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        mod = next((m for m in entry.modules if m.package == module_name), None)
        if not mod:
            packages = sorted(m.package for m in entry.modules)
            return f"ERROR: MODULE_NOT_FOUND - '{module_name}' not found. Available modules:\n" + "\n".join(f"  - {p}" for p in packages)

        lines = [f"# Module: `{mod.package}`\n"]

        try:
            rel = str(mod.path.relative_to(entry.project_dir))
        except ValueError:
            rel = str(mod.path)
        lines.append(f"**File:** `{rel}`\n")

        if mod.docstring:
            doc = mod.docstring.strip().replace("\n", " ")[:400]
            lines.append(f"### Docstring\n```\n{doc}\n```\n")

        if mod.imports:
            lines.append(f"### Imports ({len(mod.imports)})\n")
            for imp in mod.imports:
                names = ", ".join(
                    f"{n[0]}{' as ' + n[1] if n[1] else ''}" for n in imp.names
                )
                if imp.is_from_import:
                    lines.append(f"- `from {imp.module} import {names}`")
                else:
                    lines.append(f"- `import {names}`")

        if mod.variables:
            lines.append(f"\n### Module Variables ({len(mod.variables)})\n")
            for v in mod.variables:
                lines.append(f"- `{v}`")

        if mod.functions:
            lines.append(f"\n### Functions ({len(mod.functions)})\n")
            for f in mod.functions:
                decos = " ".join(f.decorators) + " " if f.decorators else ""
                lines.append(f"- `{decos}{f.signature}`")

        if mod.classes:
            lines.append(f"\n### Classes ({len(mod.classes)})\n")
            for c in mod.classes:
                bases = f"({', '.join(c.bases)})" if c.bases else ""
                decos = " ".join(c.decorators) + " " if c.decorators else ""
                methods_summary = ", ".join(
                    f"{m.name}({', '.join(p.name for p in m.parameters)})" for m in c.methods[:10]
                )
                if len(c.methods) > 10:
                    methods_summary += " ..."
                lines.append(f"- `{decos}{c.name}` {bases}")
                lines.append(f"  Methods: {len(c.methods)} — {methods_summary}")

        summary = f"\n---\n**Summary:** {len(mod.classes)} classes, {len(mod.functions)} functions, {len(mod.imports)} imports, {len(mod.variables)} variables"
        lines.append(summary)

        return "\n".join(lines)
