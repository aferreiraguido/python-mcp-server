def register(mcp, manager):

    @mcp.tool(name="multi_file_search",
              description="Searches for text across ALL currently loaded Python projects.")
    def multi_file_search(query: str, case_sensitive: bool = False) -> str:
        if not query or not query.strip():
            return "ERROR: query cannot be empty"

        projects = manager.list()
        if not projects:
            return "# Multi-File Search\n\n_No projects loaded. Call load_python_project first._"

        search_q = query if case_sensitive else query.lower()
        lines = [f"# Multi-File Search: `{query}`\n"]
        total = 0

        for proj in projects:
            proj_matches = 0
            proj_lines = []

            for func in proj.all_functions:
                body_lower = func.body_text.lower() if not case_sensitive else func.body_text
                if search_q in body_lower:
                    total += 1
                    proj_matches += 1
                    container = ""
                    for c in proj.all_classes:
                        if func in c.methods:
                            container = f" in {c.name}"
                            break
                    proj_lines.append(f"  - `{func.name}`{container}")

            if proj_matches > 0:
                lines.append(f"## {proj.name} ({proj_matches})\n")
                lines.extend(proj_lines)

        if total == 0:
            lines.append("_No results found._")
        else:
            lines.append(f"\n**Total matches:** {total} across {len(projects)} project(s)")

        return "\n".join(lines)
