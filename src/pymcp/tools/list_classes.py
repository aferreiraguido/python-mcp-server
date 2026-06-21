def register(mcp, manager):

    @mcp.tool(name="list_classes",
              description="Lists all classes in a loaded Python project.")
    def list_classes(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Classes ({entry.alias})\n"]
        lines.append(f"**Total:** {len(entry.all_classes)} classes\n")

        for c in entry.all_classes:
            bases = ", ".join(c.bases) if c.bases else "(none)"
            methods = len(c.methods)
            decos = " ".join(c.decorators) + " " if c.decorators else ""
            lines.append(f"- **{decos}{c.name}** → {bases} ({methods} methods)")

        return "\n".join(lines)
