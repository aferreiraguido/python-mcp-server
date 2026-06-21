import logging
from collections import defaultdict
from pathlib import Path

import libcst as cst

from ..analyzer_utils import get_py_files, get_rel_path, is_test_file, parse_module, name_from_call

logger = logging.getLogger(__name__)


def register(mcp, manager):

    @mcp.tool(
        name="find_test_mapping",
        description="Maps production code to tests by analyzing test file imports. Shows which modules have test coverage.",
    )
    def find_test_mapping(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Test Mapping: {entry.alias}\n"]
        project_dir = entry.project_dir
        all_py = get_py_files(project_dir)

        test_files = [p for p in all_py if is_test_file(p)]
        prod_files = [p for p in all_py if not is_test_file(p) and not _is_config_file(p)]

        if not test_files:
            lines.append("\n_No test files found._")
            lines.append("\n**Test coverage:** 0% — no tests detected")
            return "\n".join(lines)

        prod_modules = {}
        for pf in prod_files:
            rel = get_rel_path(pf, project_dir)
            mod_name = rel.replace("/", ".").replace(".py", "").replace(".__init__", "")
            prod_modules[mod_name] = rel

        test_to_prod: dict[str, set[str]] = defaultdict(set)
        prod_to_test: dict[str, set[str]] = defaultdict(set)

        for tf in test_files:
            mod = parse_module(tf)
            if mod is None:
                continue
            rel = get_rel_path(tf, project_dir)

            visitor = _TestImportVisitor()
            try:
                mod.visit(visitor)
            except Exception:
                continue

            for imp in visitor.imported_modules:
                matched = False
                for prod_mod, prod_rel in prod_modules.items():
                    if imp == prod_mod or imp.startswith(prod_mod + ".") or prod_mod.startswith(imp):
                        test_to_prod[rel].add(prod_rel)
                        prod_to_test[prod_rel].add(rel)
                        matched = True
                if not matched:
                    test_to_prod[rel].add(imp)

        if prod_to_test:
            covered = len(prod_to_test)
            total = len(prod_files)
            pct = round(covered / total * 100) if total > 0 else 0

            lines.append(f"## Coverage Summary\n")
            lines.append(f"- **{covered}/{total}** production files have tests (**{pct}%**)")
            lines.append(f"- **{len(test_files)}** test files total\n")

            lines.append("## Test Mapping (production → test files)\n")
            lines.append("| Production Module | Test Files |")
            lines.append("|-------------------|------------|")
            for prod_rel in sorted(prod_to_test.keys()):
                test_list = sorted(prod_to_test[prod_rel])
                tests_str = ", ".join(f"`{t}`" for t in test_list[:5])
                if len(test_list) > 5:
                    tests_str += f" ... +{len(test_list)-5} more"
                lines.append(f"| `{prod_rel}` | {tests_str} |")

            untested = sorted(
                get_rel_path(pf, project_dir) for pf in prod_files
                if get_rel_path(pf, project_dir) not in prod_to_test
            )
            if untested:
                lines.append(f"\n## Untested Production Files ({len(untested)})\n")
                for uf in untested[:30]:
                    lines.append(f"- `{uf}`")
                if len(untested) > 30:
                    lines.append(f"- _... and {len(untested) - 30} more_")
        else:
            lines.append("\n_Test files exist but no production code mappings were detected._")
            lines.append(f"\n### Test Files ({len(test_files)})\n")
            for tf in sorted(test_files):
                lines.append(f"- `{get_rel_path(tf, project_dir)}`")

        lines.append(f"\n---\n**Summary:** {len(prod_files)} production file(s), {len(test_files)} test file(s), {len(prod_to_test)} mapped")
        return "\n".join(lines)


def _is_config_file(path: Path) -> bool:
    name = path.name
    return name in ("setup.py", "setup.cfg", "conf.py", "conftest.py") or name.startswith("_")


class _TestImportVisitor(cst.CSTVisitor):

    def __init__(self):
        self.imported_modules: set[str] = set()

    def visit_Import(self, node: cst.Import) -> bool | None:
        for imp in node.names:
            name = name_from_call(imp.name)
            if name:
                base = name.split(".")[0]
                self.imported_modules.add(base)
        return True

    def visit_ImportFrom(self, node: cst.ImportFrom) -> bool | None:
        module = name_from_call(node.module) if node.module else ""
        if module:
            base = module.split(".")[0]
            self.imported_modules.add(base)
            self.imported_modules.add(module)
        return True
