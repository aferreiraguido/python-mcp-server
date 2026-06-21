def register(mcp, manager):

    @mcp.tool(name="find_references",
              description="Finds all references to a symbol across the project using Jedi type resolution.")
    def find_references(name: str, symbol: str, module: str = "") -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        from ..jedi_helper import has_jedi, find_references as jedi_find_references

        if not has_jedi(entry):
            return ("ERROR: TYPE_RESOLUTION_UNAVAILABLE - "
                    "Type resolution (Jedi) is not active for this project. "
                    "Load the project with type_resolution=True to use this tool.")

        results = jedi_find_references(entry, symbol, module if module else None)
        if results is None:
            return "ERROR: ANALYSIS_FAILED - Jedi could not analyze the symbol."

        lines = [f"# References: `{symbol}`\n"]
        if not results:
            lines.append("_No references found._")
        else:
            lines.append(f"**Total:** {len(results)} references\n")
            for r in results:
                fpath = r['module_path']
                if fpath and entry.project_dir:
                    try:
                        from pathlib import Path
                        fpath = str(Path(fpath).relative_to(entry.project_dir))
                    except ValueError:
                        pass
                lines.append(f"- `{fpath}` : {r['line']}:{r['column']} — `{r['description']}`")

        return "\n".join(lines)
