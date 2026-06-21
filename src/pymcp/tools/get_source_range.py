from pathlib import Path


def register(mcp, manager):

    @mcp.tool(
        name="get_source_range",
        description="Returns specific source lines from a file in a loaded Python project.",
    )
    def get_source_range(
        name: str,
        file_path: str = "",
        module_name: str = "",
        start_line: int = 1,
        end_line: int = 0,
    ) -> str:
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
            return "ERROR: PARAM_REQUIRED - Provide either 'file_path' or 'module_name'"

        try:
            lines = full_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception as e:
            return f"ERROR: READ_FAILED - {e}"

        total = len(lines)
        if end_line <= 0 or end_line > total:
            end_line = total
        if start_line < 1:
            start_line = 1
        if start_line > total:
            return f"ERROR: start_line {start_line} exceeds file length ({total} lines)"
        if start_line > end_line:
            return f"ERROR: start_line ({start_line}) > end_line ({end_line})"

        try:
            display_path = str(full_path.relative_to(entry.project_dir))
        except ValueError:
            display_path = str(full_path)

        selected = lines[start_line - 1:end_line]
        numbered = "\n".join(
            f"{i + start_line}:{line}"
            for i, line in enumerate(selected)
        )

        return (
            f"# Source: {display_path} (lines {start_line}-{end_line} of {total})\n\n"
            f"```python\n{numbered}\n```"
        )
