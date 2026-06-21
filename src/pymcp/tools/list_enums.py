from pathlib import Path
from ..code_analyzer import extract_enum_members


_ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag", "ReprEnum"}


def register(mcp, manager):

    @mcp.tool(
        name="list_enums",
        description="Lists all enum classes and their members/constants in a loaded Python project.",
    )
    def list_enums(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        candidates = []
        for mod in entry.modules:
            for c in mod.classes:
                base_names = [b.split(".")[-1] for b in c.bases]
                if any(b in _ENUM_BASES for b in base_names):
                    try:
                        rel = str(mod.path.relative_to(entry.project_dir))
                    except ValueError:
                        rel = str(mod.path)
                    candidates.append((c, mod, rel))

        if not candidates:
            return f"# Enums ({entry.alias})\n\n_No enum classes found._"

        lines = [f"# Enums ({entry.alias})\n"]
        lines.append(f"**Total:** {len(candidates)} enum class(es)\n")

        for cls, mod, rel_path in sorted(candidates, key=lambda x: x[0].name):
            lines.append(f"## `{cls.name}`")
            lines.append(f"- **Module:** `{mod.package}`")
            lines.append(f"- **File:** `{rel_path}` (line {cls.start_line})")
            lines.append(f"- **Bases:** {', '.join(cls.bases)}")

            if cls.docstring:
                doc = cls.docstring.strip().replace("\n", " ")[:200]
                lines.append(f"- **Docstring:** {doc}")

            members = _get_enum_members(cls, mod)
            if members:
                lines.append(f"\n  **Members ({len(members)}):**\n")
                for m_name, m_value in members:
                    lines.append(f"  - `{m_name}` = {m_value}")
            else:
                lines.append("\n  _No members detected._")

            if cls.methods:
                lines.append(f"\n  **Methods ({len(cls.methods)}):**")
                for m in cls.methods:
                    lines.append(f"  - `{m.name}{'()' if not m.parameters else '(' + ', '.join(p.name for p in m.parameters) + ')'}`")

            lines.append("")

        return "\n".join(lines)


def _get_enum_members(cls, mod) -> list[tuple[str, str]]:
    try:
        source = mod.path.read_text(encoding="utf-8", errors="replace")
        lines_list = source.splitlines()
        if cls.start_line > 0:
            class_lines = lines_list[cls.start_line:cls.end_line]
        else:
            _, class_lines = _find_class_lines(source, cls.name)
        class_body = "\n".join(class_lines) if class_lines else ""
        return extract_enum_members(class_body)
    except Exception:
        return []


def _find_class_lines(source: str, class_name: str) -> list[str]:
    lines = source.splitlines()
    start = -1
    depth = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith(f"class {class_name}") or stripped.startswith(f"class {class_name}("):
            start = i
        elif start >= 0:
            if ":" in stripped and depth == 0 and stripped.endswith(":"):
                pass
            depth += stripped.count("(") - stripped.count(")")
            depth += stripped.count("{") - stripped.count("}")
            if depth <= 0 and stripped and not stripped.startswith(" ") and not stripped.startswith("\t"):
                return lines[start:i]
    if start >= 0:
        return lines[start:]
    return []

