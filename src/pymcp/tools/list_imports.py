def register(mcp, manager):

    @mcp.tool(name="list_imports",
              description="Lists all imports in a loaded Python project.")
    def list_imports(name: str, module: str = "") -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        imports = entry.all_imports
        if module:
            mod = next((m for m in entry.modules if m.package == module), None)
            if not mod:
                return f"ERROR: NOT_FOUND - Module '{module}' not found"
            imports = mod.imports

        lines = [f"# Imports ({entry.alias})" + (f" — {module}" if module else "")]
        lines.append(f"\n**Total:** {len(imports)} import statements\n")

        from_imports = [i for i in imports if i.is_from_import]
        direct_imports = [i for i in imports if not i.is_from_import]

        if from_imports:
            lines.append(f"### From imports ({len(from_imports)})\n")
            for i in sorted(from_imports, key=lambda x: x.module):
                names = ", ".join(f"{n[0]}{' as ' + n[1] if n[1] else ''}" for n in i.names)
                lines.append(f"- `from {i.module} import {names}`")

        if direct_imports:
            lines.append(f"\n### Direct imports ({len(direct_imports)})\n")
            for i in direct_imports:
                names = ", ".join(f"{n[0]}{' as ' + n[1] if n[1] else ''}" for n in i.names)
                lines.append(f"- `import {names}`")

        return "\n".join(lines)
