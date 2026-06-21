from collections import defaultdict


def register(mcp, manager):

    @mcp.tool(
        name="module_dependency_graph",
        description="Shows module dependency relationships (who imports whom) across a loaded Python project.",
    )
    def module_dependency_graph(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Module Dependency Graph: {entry.alias}\n"]

        project_packages = set(m.package for m in entry.modules)
        dep_map: dict[str, set[str]] = defaultdict(set)
        ext_dep_map: dict[str, set[str]] = defaultdict(set)

        for mod in entry.modules:
            for imp in mod.imports:
                if imp.is_from_import:
                    candidate = imp.module.split(".")[0]
                else:
                    candidate = imp.names[0][0].split(".")[0] if imp.names else ""

                if candidate in project_packages:
                    dep_map[mod.package].add(candidate)
                elif candidate and not candidate.startswith("_"):
                    ext_dep_map[mod.package].add(candidate)

        modules_with_deps = {pkg for pkg in dep_map if dep_map[pkg]}
        modules_with_ext = {pkg for pkg in ext_dep_map if ext_dep_map[pkg]}
        all_referenced = sorted(set(
            list(dep_map.keys()) + [d for deps in dep_map.values() for d in deps]
        ))

        if dep_map:
            lines.append(f"### Internal Dependencies ({len(dep_map)} module(s) with deps)\n")
            for src in sorted(dep_map.keys()):
                targets = sorted(dep_map[src])
                lines.append(f"- **`{src}`** → {', '.join(f'`{t}`' for t in targets)}")
        else:
            lines.append("### Internal Dependencies\n_None — no cross-module imports detected._\n")

        if modules_with_ext:
            lines.append(f"\n### External Dependencies\n")
            ext_all = sorted(set(
                d for deps in ext_dep_map.values() for d in deps
            ))
            for ext in ext_all:
                users = sorted(src for src, deps in ext_dep_map.items() if ext in deps)
                lines.append(f"- **`{ext}`** → used by {', '.join(f'`{u}`' for u in users)}")
        else:
            lines.append("\n### External Dependencies\n_None detected._\n")

        # Dependency-free modules
        standalone = sorted(
            pkg for pkg in project_packages
            if pkg not in dep_map and pkg not in modules_with_ext
        )
        if standalone:
            lines.append(f"\n### Standalone Modules (no dependencies on other project modules)\n")
            for pkg in standalone:
                lines.append(f"- `{pkg}`")

        lines.append(f"\n---\n**Total modules:** {len(entry.modules)}, "
                     f"**Dependency edges:** {sum(len(v) for v in dep_map.values())}")

        return "\n".join(lines)
