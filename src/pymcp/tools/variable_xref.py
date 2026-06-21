from ..code_analyzer import extract_variable_refs


def register(mcp, manager):

    @mcp.tool(
        name="variable_xref",
        description="Cross-references a variable across the project: shows where it's defined, assigned, and read.",
    )
    def variable_xref(name: str, variable_name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Variable Cross-Reference: `{variable_name}`\n"]

        # 1. Module-level declarations
        declarations = []
        for mod in entry.modules:
            if variable_name in mod.variables:
                try:
                    rel = str(mod.path.relative_to(entry.project_dir))
                except ValueError:
                    rel = str(mod.path)
                declarations.append((mod.package, rel))

        if declarations:
            lines.append(f"### Declarations (module-level)\n")
            for pkg, fpath in declarations:
                lines.append(f"- `{pkg}` ({fpath})")
        else:
            lines.append("### Declarations\n_No module-level declaration found_\n")

        # 2. References in function bodies
        reads = []
        writes = []
        funcs_with_refs = 0

        for func in entry.all_functions:
            refs = extract_variable_refs(func.body_text, variable_name)
            if not refs:
                continue
            funcs_with_refs += 1
            container = ""
            for c in entry.all_classes:
                if func in c.methods:
                    container = f" (in `{c.name}`)"
                    break
            for ref in refs:
                entry_str = f"  - `{func.signature}`{container} line ~{ref['line']}"
                if ref["kind"] == "read":
                    reads.append(entry_str)
                else:
                    writes.append(entry_str)

        if writes:
            lines.append(f"### Writes/Assignments ({len(writes)})\n")
            lines.extend(writes[:30])
            if len(writes) > 30:
                lines.append(f"  - ... and {len(writes) - 30} more")

        if reads:
            lines.append(f"\n### Reads/References ({len(reads)})\n")
            lines.extend(reads[:30])
            if len(reads) > 30:
                lines.append(f"  - ... and {len(reads) - 30} more")

        if not declarations and funcs_with_refs == 0:
            lines.append("_No references found anywhere in the project._")

        lines.append(f"\n---\n**Summary:** {len(declarations)} declarations, {len(writes)} writes, {len(reads)} reads across {funcs_with_refs} function(s)")

        return "\n".join(lines)
