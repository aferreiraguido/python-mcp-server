def register(mcp, manager):

    @mcp.tool(name="find_definition",
              description="Finds the definition of a symbol (class, function, variable) using Jedi type resolution.")
    def find_definition(name: str, symbol: str, module: str = "") -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        from ..jedi_helper import has_jedi, find_definition as jedi_find_definition

        if not has_jedi(entry):
            return ("ERROR: TYPE_RESOLUTION_UNAVAILABLE - "
                    "Type resolution (Jedi) is not active for this project. "
                    "Load the project with type_resolution=True to use this tool.")

        results = jedi_find_definition(entry, symbol, module if module else None)
        if results is None:
            return "ERROR: ANALYSIS_FAILED - Jedi could not analyze the symbol."

        lines = [f"# Definition: `{symbol}`\n"]
        if not results:
            lines.append("_No definition found._")
        else:
            for r in results:
                lines.append(f"- **{r['name']}**")
                lines.append(f"  - Type: `{r['type']}`")
                lines.append(f"  - File: `{r['module_path']}`")
                lines.append(f"  - Line: {r['line']}:{r['column']}")
                lines.append(f"  - Description: `{r['description']}`")

        return "\n".join(lines)
