def register(mcp, manager):

    @mcp.tool(name="list_decorators",
              description="Lists all decorators used across a Python project with counts.")
    def list_decorators(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        deco_counts = entry.all_decorators
        sorted_decos = sorted(deco_counts.items(), key=lambda x: -x[1])

        lines = [f"# Decorators ({entry.alias})\n"]
        lines.append(f"**Total distinct decorators:** {len(deco_counts)}\n")

        lines.append(f"| Decorator | Count |")
        lines.append(f"|-----------|-------|")
        for deco, count in sorted_decos:
            lines.append(f"| `{deco}` | {count} |")

        return "\n".join(lines)
