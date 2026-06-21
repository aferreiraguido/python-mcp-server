def register(mcp, manager):

    @mcp.tool(name="load_python_project",
              description="Loads a Python project for analysis. Accepts local path, Git URL, or archive (.zip/.tar.gz).")
    def load_python_project(
        source: str,
        alias: str = "",
        expiry_minutes: int = 10,
        type_resolution: bool = False,
    ) -> str:
        try:
            effective_alias = alias if alias else None
            entry = manager.load(source, effective_alias, expiry_minutes, type_resolution)
            modules = len(entry.modules)
            classes = len(entry.all_classes)
            funcs = len(entry.all_functions)
            return (
                f"Python project loaded: {entry.name} "
                f"({modules} modules, {classes} classes, {funcs} functions) "
                f"[build: {entry.build_info.build_type}]"
            )
        except FileNotFoundError as e:
            return f"ERROR: FILE_NOT_FOUND - {e}"
        except NotADirectoryError as e:
            return f"ERROR: INVALID_PARAMS - {e}"
        except ValueError as e:
            return f"ERROR: INVALID_PARAMS - {e}"
        except Exception as e:
            return f"ERROR: INTERNAL_ERROR - {e}"
