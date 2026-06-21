def register(mcp, manager):

    @mcp.tool(name="list_modules",
              description="Lists all Python modules in a loaded project.")
    def list_modules(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Modules ({entry.alias})\n"]
        lines.append(f"**Total:** {len(entry.modules)} modules\n")

        for m in entry.modules:
            rel = m.path.relative_to(entry.project_dir).as_posix() if m.path else m.package
            classes = len(m.classes)
            funcs = len(m.functions)
            lines.append(f"- **{m.package}** (`{rel}`) — {classes} classes, {funcs} functions")

        return "\n".join(lines)
