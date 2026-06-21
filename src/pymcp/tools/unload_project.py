def register(mcp, manager):

    @mcp.tool(name="unload_python_project",
              description="Removes a loaded Python project from memory.")
    def unload_python_project(name: str) -> str:
        entry = manager.remove(name)
        if entry:
            return f"Project '{name}' unloaded successfully."
        return f"ERROR: NOT_FOUND - No project found with name or alias '{name}'"
