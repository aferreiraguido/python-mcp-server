import logging
import textwrap
from typing import Optional

import libcst as cst

logger = logging.getLogger(__name__)


def _parse_body(body_text: str):
    dedented = textwrap.dedent(body_text)
    if not dedented.strip():
        return None
    try:
        return cst.parse_module(dedented)
    except Exception:
        pass
    try:
        return cst.parse_module(f"pass\n{dedented}")
    except Exception:
        return None


def extract_calls(body_text: str) -> list[str]:
    module = _parse_body(body_text)
    if module is None:
        return []
    try:
        collector = _CallCollector()
        module.visit(collector)
        return collector.calls
    except Exception as e:
        logger.debug("Failed to extract calls: %s", e)
        return []


def extract_variable_refs(body_text: str, var_name: str) -> list[dict]:
    module = _parse_body(body_text)
    if module is None:
        return []
    try:
        visitor = _VarRefVisitor(var_name)
        module.visit(visitor)
        return visitor.refs
    except Exception as e:
        logger.debug("Failed to extract var refs: %s", e)
        return []


def extract_enum_members(class_body_text: str) -> list[tuple[str, str]]:
    module = _parse_body(class_body_text)
    if module is None:
        return []
    try:
        visitor = _EnumMemberVisitor(module)
        module.visit(visitor)
        return visitor.members
    except Exception as e:
        logger.debug("Failed to extract enum members: %s", e)
        return []


class _CallCollector(cst.CSTVisitor):

    def __init__(self):
        self.calls = []

    def visit_Call(self, node: cst.Call) -> Optional[bool]:
        name = _get_call_name(node.func)
        if name:
            self.calls.append(name)
        return True


def _get_call_name(node) -> Optional[str]:
    if isinstance(node, cst.Name):
        return node.value
    if isinstance(node, cst.Attribute):
        parts = []
        current = node
        while isinstance(current, cst.Attribute):
            parts.append(current.attr.value)
            current = current.value
        if isinstance(current, cst.Name):
            parts.append(current.value)
        return ".".join(reversed(parts))
    return None


class _VarRefVisitor(cst.CSTVisitor):

    def __init__(self, var_name: str):
        self.var_name = var_name
        self.refs = []
        self._write_positions: set[tuple[int, int]] = set()

    def visit_Assign(self, node: cst.Assign) -> Optional[bool]:
        for target in node.targets:
            self._mark_write_targets(target.target)
        return True

    def visit_AnnAssign(self, node: cst.AnnAssign) -> Optional[bool]:
        t = node.target
        if isinstance(t, cst.Name) and t.value == self.var_name:
            self._write_positions.add((t.lineno, t.col_offset))
        return True

    def visit_AugAssign(self, node: cst.AugAssign) -> Optional[bool]:
        t = node.target
        if isinstance(t, cst.Name) and t.value == self.var_name:
            self._write_positions.add((t.lineno, t.col_offset))
        return True

    def visit_Name(self, node: cst.Name) -> Optional[bool]:
        if node.value == self.var_name:
            pos = (node.lineno, node.col_offset)
            kind = "write" if pos in self._write_positions else "read"
            self.refs.append({
                "kind": kind,
                "line": node.lineno,
            })
        return True

    def _mark_write_targets(self, node) -> None:
        if isinstance(node, cst.Name) and node.value == self.var_name:
            self._write_positions.add((node.lineno, node.col_offset))
        elif isinstance(node, (cst.Tuple, cst.List)):
            for el in getattr(node, "elements", []):
                self._mark_write_targets(el.value)
        elif isinstance(node, cst.StarredElement):
            self._mark_write_targets(node.value)


class _EnumMemberVisitor(cst.CSTVisitor):

    def __init__(self, module: cst.Module):
        self._module = module
        self.members: list[tuple[str, str]] = []

    def visit_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> Optional[bool]:
        for stmt in node.body:
            if isinstance(stmt, cst.Assign):
                for target in stmt.targets:
                    t = target.target
                    if isinstance(t, cst.Name):
                        value_str = _member_value_str(stmt.value, self._module)
                        self.members.append((t.value, value_str))
        return True


def _member_value_str(node, module) -> str:
    if node is None:
        return ""
    try:
        return module.code_for_node(node)
    except Exception:
        pass
    try:
        return str(node)
    except Exception:
        return ""
