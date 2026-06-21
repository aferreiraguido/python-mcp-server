def register(mcp, manager):

    @mcp.tool(name="list_functions",
              description="Lists all functions and methods in a loaded Python project.")
    def list_functions(name: str, module: str = "") -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        funcs = entry.all_functions
        if module:
            mod = next((m for m in entry.modules if m.package == module), None)
            if not mod:
                return f"ERROR: NOT_FOUND - Module '{module}' not found"
            funcs = mod.functions + [m for c in mod.classes for m in c.methods]

        lines = [f"# Functions ({entry.alias})" + (f" — {module}" if module else "")]
        lines.append(f"\n**Total:** {len(funcs)} functions\n")

        for f in sorted(funcs, key=lambda x: x.name):
            decos = " ".join(f.decorators) + " " if f.decorators else ""
            kind = "method" if f.is_method else "function"
            lines.append(f"- `{decos}{f.signature}` ({kind})")

        return "\n".join(lines)
