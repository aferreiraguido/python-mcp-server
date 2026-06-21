from ..code_analyzer import extract_calls


def register(mcp, manager):

    @mcp.tool(
        name="call_chain",
        description="Static call graph: shows which functions are called by a given function and which call it.",
    )
    def call_chain(name: str, function_name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        func = next((f for f in entry.all_functions if f.name == function_name), None)
        if not func:
            all_names = sorted(set(f.name for f in entry.all_functions))
            similar = [n for n in all_names if function_name.lower() in n.lower()][:5]
            msg = f"ERROR: NOT_FOUND - Function '{function_name}' not found."
            if similar:
                msg += f" Did you mean: {', '.join(similar)}?"
            return msg

        project_func_names = set(f.name for f in entry.all_functions)
        calls = extract_calls(func.body_text)

        internal_calls = []
        external_calls = []
        for call in calls:
            base = call.split(".")[0]
            if call in project_func_names:
                internal_calls.append(call)
            elif base in project_func_names:
                internal_calls.append(call)
            else:
                external_calls.append(call)

        callers = []
        for f in entry.all_functions:
            if f.name == function_name:
                continue
            f_calls = extract_calls(f.body_text)
            if function_name in f_calls:
                callers.append(f.name)

        container = ""
        for c in entry.all_classes:
            if func in c.methods:
                container = f" (method of `{c.name}`)"
                break

        lines = [f"# Call Chain: `{function_name}`{container}\n"]
        lines.append(f"**Signature:** `{func.signature}`")
        if func.docstring:
            doc = func.docstring.strip().replace("\n", " ")[:200]
            lines.append(f"**Docstring:** {doc}")
        lines.append("")

        if internal_calls:
            unique_internal = sorted(set(internal_calls))
            lines.append(f"### Calls within project ({len(unique_internal)})\n")
            for callee in unique_internal:
                lines.append(f"- `{callee}`")
        else:
            lines.append("### Calls within project\n_None_\n")

        if external_calls:
            unique_external = sorted(set(external_calls))
            lines.append(f"### External calls ({len(unique_external)})\n")
            for callee in unique_external:
                lines.append(f"- `{callee}`")
        else:
            lines.append("### External calls\n_None_\n")

        if callers:
            lines.append(f"### Called by ({len(callers)})\n")
            for caller in sorted(set(callers)):
                lines.append(f"- `{caller}`")
        else:
            lines.append("### Called by\n_No callers found in project_\n")

        return "\n".join(lines)
