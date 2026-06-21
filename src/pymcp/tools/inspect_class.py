def register(mcp, manager):

    @mcp.tool(name="inspect_class",
              description="Deep-dives into a specific class: bases, methods, decorators, docstring.")
    def inspect_class(name: str, class_name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        cls = next((c for c in entry.all_classes if c.name == class_name), None)
        if not cls:
            all_names = [c.name for c in entry.all_classes]
            return f"ERROR: NOT_FOUND - Class '{class_name}' not found. Available: {', '.join(all_names)}"

        lines = [f"# Class: `{cls.name}`\n"]
        lines.append(f"| Property | Value |")
        lines.append(f"|----------|-------|")

        if cls.bases:
            lines.append(f"| **Bases** | {', '.join(cls.bases)} |")
        if cls.decorators:
            lines.append(f"| **Decorators** | {' '.join(cls.decorators)} |")
        lines.append(f"| **Methods** | {len(cls.methods)} |")
        lines.append(f"| **Lines** | {cls.start_line}-{cls.end_line} |")

        if cls.docstring:
            doc = cls.docstring.strip().replace("\n", " ")[:200]
            lines.append(f"\n### Docstring\n```\n{doc}\n```")

        if cls.methods:
            lines.append(f"\n### Methods ({len(cls.methods)})\n")
            for m in cls.methods:
                decos = " ".join(m.decorators) + " " if m.decorators else ""
                params = ", ".join(f"{p.name}: {p.type_hint}" if p.type_hint else p.name for p in m.parameters)
                ret = f" -> {m.return_type}" if m.return_type else ""
                lines.append(f"- `{decos}{m.name}({params}){ret}`")

        if cls.class_vars:
            lines.append(f"\n### Class Variables\n")
            for v in cls.class_vars:
                lines.append(f"- `{v}`")

        return "\n".join(lines)
