def register(mcp, manager):

    @mcp.tool(name="inspect_function",
              description="Deep-dives into a specific function: signature, parameters, decorators, body.")
    def inspect_function(name: str, function_name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        func = next((f for f in entry.all_functions if f.name == function_name), None)
        if not func:
            all_names = [f.name for f in entry.all_functions]
            return f"ERROR: NOT_FOUND - Function '{function_name}' not found. Available: {', '.join(sorted(set(all_names)))}"

        lines = [f"# Function: `{func.signature}`\n"]
        lines.append(f"| Property | Value |")
        lines.append(f"|----------|-------|")
        lines.append(f"| **Kind** | {'method' if func.is_method else 'function'} |")
        lines.append(f"| **Async** | {'Yes' if func.is_async else 'No'} |")
        lines.append(f"| **Lines** | {func.start_line}-{func.end_line} |")
        if func.decorators:
            lines.append(f"| **Decorators** | {' '.join(func.decorators)} |")

        if func.parameters:
            lines.append(f"\n### Parameters ({len(func.parameters)})\n")
            lines.append(f"| Name | Type | Default |")
            lines.append(f"|------|------|---------|")
            for p in func.parameters:
                default = p.default_value or ""
                lines.append(f"| `{p.name}` | `{p.type_hint or ''}` | `{default}` |")

        if func.return_type:
            lines.append(f"\n**Return type:** `{func.return_type}`")

        if func.docstring:
            doc = func.docstring.strip().replace("\n", " ")[:300]
            lines.append(f"\n### Docstring\n```\n{doc}\n```")

        if func.body_text:
            lines.append(f"\n### Body\n```python\n{func.body_text[:1500]}\n```")
            if len(func.body_text) > 1500:
                lines.append(f"\n_... ({len(func.body_text) - 1500} more characters)_")

        return "\n".join(lines)
