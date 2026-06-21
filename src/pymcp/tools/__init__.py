import functools
import logging

from mcp.server.fastmcp import FastMCP
from ..project_manager import ProjectManager

logger = logging.getLogger(__name__)


def _patch_tool_registration(mcp: FastMCP) -> None:
    def _make_logger(name: str):
        def log(fn):
            _name = name

            @functools.wraps(fn)
            def wrapper(*args, **kwargs):
                logger.info("Tool called: %s", _name)
                return fn(*args, **kwargs)

            return wrapper

        return log

    original = mcp.tool

    def patched(name=None, description=None, **kwargs):
        if callable(name):
            fn = name
            log = _make_logger(fn.__name__)
            return original(log(fn))
        else:

            def decorator(fn):
                log = _make_logger(name or fn.__name__)
                return original(name=name, description=description, **kwargs)(log(fn))

            return decorator

    mcp.tool = patched


def register_all(mcp: FastMCP, manager: ProjectManager) -> None:
    _patch_tool_registration(mcp)

    from .load_project import register as r1
    from .list_loaded import register as r2
    from .unload_project import register as r3
    from .project_metadata import register as r4
    from .detect_build import register as r5
    from .list_modules import register as r6
    from .list_classes import register as r7
    from .list_functions import register as r8
    from .inspect_class import register as r9
    from .inspect_function import register as r10
    from .list_imports import register as r11
    from .list_decorators import register as r12
    from .find_decorated import register as r13
    from .class_hierarchy import register as r14
    from .search_source import register as r15
    from .multi_file_search import register as r16
    from .detect_framework import register as r17
    from .find_definition import register as r18
    from .find_references import register as r19
    from .get_file_content import register as r20
    from .validate_code_reference import register as r21
    from .resolve_type import register as r22
    from .inspect_module import register as r23
    from .call_chain import register as r24
    from .variable_xref import register as r25
    from .list_enums import register as r26
    from .get_source_range import register as r27
    from .module_dependency_graph import register as r28
    from .list_methods_by_return_type import register as r29
    from .find_entry_points import register as r30
    from .list_api_endpoints import register as r31
    from .extract_environment_dependencies import register as r32
    from .list_side_effects import register as r33
    from .analyze_error_handling import register as r34
    from .list_public_api import register as r35
    from .find_test_mapping import register as r36
    from .extract_domain_vocabulary import register as r37

    r1(mcp, manager)
    r2(mcp, manager)
    r3(mcp, manager)
    r4(mcp, manager)
    r5(mcp, manager)
    r6(mcp, manager)
    r7(mcp, manager)
    r8(mcp, manager)
    r9(mcp, manager)
    r10(mcp, manager)
    r11(mcp, manager)
    r12(mcp, manager)
    r13(mcp, manager)
    r14(mcp, manager)
    r15(mcp, manager)
    r16(mcp, manager)
    r17(mcp, manager)
    r18(mcp, manager)
    r19(mcp, manager)
    r20(mcp, manager)
    r21(mcp, manager)
    r22(mcp, manager)
    r23(mcp, manager)
    r24(mcp, manager)
    r25(mcp, manager)
    r26(mcp, manager)
    r27(mcp, manager)
    r28(mcp, manager)
    r29(mcp, manager)
    r30(mcp, manager)
    r31(mcp, manager)
    r32(mcp, manager)
    r33(mcp, manager)
    r34(mcp, manager)
    r35(mcp, manager)
    r36(mcp, manager)
    r37(mcp, manager)
