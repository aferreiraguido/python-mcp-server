def register(mcp, manager):

    @mcp.tool(
        name="list_methods_by_return_type",
        description="Lists all functions and methods that return a specific type annotation.",
    )
    def list_methods_by_return_type(name: str, return_type: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        clean_type = return_type.strip().lstrip("|")

        matches = []
        for func in entry.all_functions:
            if func.return_type and clean_type in func.return_type:
                container = ""
                for c in entry.all_classes:
                    if func in c.methods:
                        container = c.name
                        break
                matches.append((func, container))

        if not matches:
            all_return_types = sorted(set(
                f.return_type for f in entry.all_functions if f.return_type
            ))
            msg = f"# Functions returning `{clean_type}`\n\n_No matches found._"
            if all_return_types:
                sample = all_return_types[:15]
                msg += f"\n\nReturn types available in project: {', '.join(f'`{t}`' for t in sample)}"
            return msg

        lines = [f"# Functions returning `{clean_type}`\n"]
        lines.append(f"**Total:** {len(matches)} function(s)\n")

        lines.append("| Function | Kind | Container | Return type |")
        lines.append("|----------|------|-----------|-------------|")
        for func, container in sorted(matches, key=lambda x: x[0].name):
            kind = "method" if func.is_method else "function"
            container_name = f"`{container}`" if container else ""
            lines.append(f"| `{func.signature}` | {kind} | {container_name} | `{func.return_type}` |")

        return "\n".join(lines)
