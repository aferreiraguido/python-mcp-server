def register(mcp, manager):

    @mcp.tool(name="list_loaded_projects",
              description="Lists all Python projects currently loaded in memory.")
    def list_loaded_projects() -> str:
        projects = manager.list()
        if not projects:
            return "# Loaded Projects\n\n_No projects loaded._"

        lines = ["# Loaded Projects\n"]
        for p in projects:
            expiry = p.expiry_date.strftime("%H:%M:%S") if p.expiry_date else "never"
            lines.append(
                f"- **{p.alias}** ({p.name}) — "
                f"{len(p.modules)} modules, "
                f"{len(p.all_classes)} classes, "
                f"{len(p.all_functions)} functions "
                f"[build: {p.build_info.build_type}] "
                f"[expires: {expiry}]"
            )
        return "\n".join(lines)
