def register(mcp, manager):

    @mcp.tool(name="project_metadata",
              description="Retrieves metadata about a loaded Python project.")
    def project_metadata(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Project Metadata: {entry.alias}\n"]

        lines.append(f"| Field | Value |")
        lines.append(f"|-------|-------|")
        lines.append(f"| **Name** | {entry.name} |")
        lines.append(f"| **Alias** | {entry.alias} |")
        lines.append(f"| **Build** | {entry.build_info.build_type} |")
        lines.append(f"| **Build detail** | {entry.build_info.detail} |")
        lines.append(f"| **Directory** | {entry.project_dir} |")
        lines.append(f"| **Modules** | {len(entry.modules)} |")
        lines.append(f"| **Classes** | {len(entry.all_classes)} |")
        lines.append(f"| **Functions/Methods** | {len(entry.all_functions)} |")
        lines.append(f"| **Imports** | {len(entry.all_imports)} |")
        lines.append(f"| **Decorators** | {len(entry.all_decorators)} |")
        lines.append(f"| **Python version** | {entry.build_info.python_version or 'N/A'} |")
        if entry.build_info.dependencies:
            lines.append(f"| **Dependencies** | {len(entry.build_info.dependencies)} |")
        lines.append(f"| **Type resolution** | {'Jedi' if entry.jedi_project else 'LibCST (noclasspath)'} |")

        if entry.build_info.dependencies:
            lines.append(f"\n## Dependencies ({len(entry.build_info.dependencies)})\n")
            for dep in entry.build_info.dependencies[:20]:
                lines.append(f"- {dep}")
            if len(entry.build_info.dependencies) > 20:
                lines.append(f"- ... and {len(entry.build_info.dependencies) - 20} more")

        return "\n".join(lines)
