def register(mcp, manager):

    @mcp.tool(name="class_hierarchy",
              description="Shows inheritance hierarchy for a class (direct bases and subclasses).")
    def class_hierarchy(name: str, class_name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        cls = next((c for c in entry.all_classes if c.name == class_name), None)
        if not cls:
            all_names = [c.name for c in entry.all_classes]
            return f"ERROR: NOT_FOUND - Class '{class_name}' not found. Available: {', '.join(all_names)}"

        lines = [f"# Class Hierarchy: `{class_name}`\n"]

        bases_text = ", ".join(cls.bases) if cls.bases else "(none)"
        lines.append(f"**Direct bases:** {bases_text}\n")

        lines.append("### Inheritance\n")
        indent = "  "
        lines.append(f"- **{cls.name}**")
        for base in cls.bases:
            lines.append(f"{indent}↑ {base}")

        subclasses = [c for c in entry.all_classes if class_name in c.bases]
        if subclasses:
            lines.append(f"\n### Direct Subclasses\n")
            for sc in subclasses:
                lines.append(f"- **{sc.name}** ({len(sc.methods)} methods, decorators: {' '.join(sc.decorators) if sc.decorators else 'none'})")

        return "\n".join(lines)
