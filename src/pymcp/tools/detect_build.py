def register(mcp, manager):

    @mcp.tool(name="detect_build_system",
              description="Shows the detected build system for a loaded Python project.")
    def detect_build_system(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        bi = entry.build_info
        lines = [f"# Build System: {entry.alias}\n"]
        lines.append(f"| Aspect | Value |")
        lines.append(f"|--------|-------|")
        lines.append(f"| **Build type** | {bi.build_type} |")
        lines.append(f"| **Detail** | {bi.detail} |")
        lines.append(f"| **Project dir** | {bi.project_dir} |")
        if bi.python_version:
            lines.append(f"| **Python version** | {bi.python_version} |")

        lines.append(f"\n## Detected Files\n")
        import os
        files_to_check = ["pyproject.toml", "setup.py", "setup.cfg", "Pipfile",
                          "requirements.txt", "environment.yml", "tox.ini"]
        for fname in files_to_check:
            found = os.path.exists(os.path.join(str(bi.project_dir), fname))
            lines.append(f"- `{fname}`: {'✅ found' if found else '—'}")

        if bi.dependencies:
            lines.append(f"\n## Dependencies ({len(bi.dependencies)})\n")
            for dep in bi.dependencies[:15]:
                lines.append(f"- {dep}")
            if len(bi.dependencies) > 15:
                lines.append(f"- ... and {len(bi.dependencies) - 15} more")

        return "\n".join(lines)
