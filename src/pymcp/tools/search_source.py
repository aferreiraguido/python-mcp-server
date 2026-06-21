def register(mcp, manager):

    @mcp.tool(name="search_source",
              description="Searches for text within the source code of a loaded Python project across all elements.")
    def search_source(name: str, query: str, case_sensitive: bool = False) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        if not query or not query.strip():
            return "ERROR: query cannot be empty"

        search_q = query if case_sensitive else query.lower()
        lines = [f"# Search Results for `{query}` in {entry.name}\n"]
        total = 0

        for func in entry.all_functions:
            body_lower = func.body_text.lower() if not case_sensitive else func.body_text
            if search_q in body_lower:
                total += 1
                container = ""
                for c in entry.all_classes:
                    if func in c.methods:
                        container = f" in {c.name}"
                        break
                lines.append(f"- `{func.signature}`{container}")
                snippet = _extract_snippet(func.body_text, query, case_sensitive)
                if snippet:
                    lines.append(f"  ```python\n  {snippet}\n  ```")

        if total == 0:
            lines.append("_No results found._")
        else:
            lines.append(f"\n**Total matches:** {total}")

        return "\n".join(lines)


def _extract_snippet(text: str, query: str, case_sensitive: bool) -> str:
    search_text = text if case_sensitive else text.lower()
    search_query = query if case_sensitive else query.lower()
    idx = search_text.find(search_query)
    if idx < 0:
        return None
    start = max(0, idx - 60)
    end = min(len(text), idx + len(query) + 60)
    snippet = text[start:end].replace("\n", " ").replace("\r", " ").strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet
