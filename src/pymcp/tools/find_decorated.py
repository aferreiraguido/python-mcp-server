def register(mcp, manager):

    @mcp.tool(name="find_decorated_elements",
              description="Finds all classes or functions decorated with a specific decorator.")
    def find_decorated_elements(name: str, decorator: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        clean_deco = decorator.strip().lstrip("@")
        results = []

        for c in entry.all_classes:
            for d in c.decorators:
                if clean_deco in d or decorator in d:
                    results.append(("class", c.name, ""))
                    break

        for f in entry.all_functions:
            for d in f.decorators:
                if clean_deco in d or decorator in d:
                    container = ""
                    for c in entry.all_classes:
                        if f in c.methods:
                            container = c.name
                            break
                    results.append(("method" if f.is_method else "function",
                                    f.name,
                                    f" in {container}" if container else ""))
                    break

        lines = [f"# Elements decorated with `@{clean_deco}`\n"]
        if not results:
            lines.append(f"_No elements found with `@{clean_deco}`._")
        else:
            for kind, elem_name, container in results:
                lines.append(f"- `{kind}` **{elem_name}**{container}")

        lines.append(f"\n**Total:** {len(results)}")

        return "\n".join(lines)
