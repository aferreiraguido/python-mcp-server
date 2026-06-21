from pathlib import Path


def register(mcp, manager):

    @mcp.tool(
        name="get_file_content",
        description="Reads the raw source content of a file from a loaded Python project.",
    )
    def get_file_content(name: str, file_path: str = "", module_name: str = "") -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        if module_name:
            mod = next((m for m in entry.modules if m.package == module_name), None)
            if not mod:
                packages = [m.package for m in entry.modules]
                return f"ERROR: MODULE_NOT_FOUND - '{module_name}' not found. Available: {', '.join(packages)}"
            full_path = mod.path
        elif file_path:
            full_path = entry.project_dir / file_path
            if not full_path.exists() or not full_path.is_file():
                return f"ERROR: FILE_NOT_FOUND - '{file_path}' not found in project {entry.name}"
        else:
            return "ERROR: PARAM_REQUIRED - Provide either 'file_path' (relative path) or 'module_name'"

        try:
            content = full_path.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            return f"ERROR: READ_FAILED - {e}"

        try:
            display_path = str(full_path.relative_to(entry.project_dir))
        except ValueError:
            display_path = str(full_path)

        return f"# File: {display_path}\n\n```python\n{content}\n```"
