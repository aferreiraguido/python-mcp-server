def register(mcp, manager):

    @mcp.tool(name="detect_framework",
              description="Detects web framework and common libraries used in a Python project.")
    def detect_framework(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        imports_str = " ".join(
            i.module for i in entry.all_imports
        )
        import_names = set()
        for i in entry.all_imports:
            for n, _ in i.names:
                import_names.add(n)
            if i.module:
                import_names.add(i.module.split(".")[0])

        decos = set(entry.all_decorators.keys())

        frameworks = {}

        # Web frameworks
        if any("flask" in s for s in import_names):
            frameworks["Flask"] = "Web framework"
        if any("django" in s for s in import_names):
            frameworks["Django"] = "Web framework"
        if any("fastapi" in s for s in import_names):
            frameworks["FastAPI"] = "Web framework"
        if any("starlette" in s for s in import_names):
            frameworks["Starlette"] = "ASGI framework"
        if any("aiohttp" in s for s in import_names):
            frameworks["aiohttp"] = "Async HTTP"
        if any("tornado" in s for s in import_names):
            frameworks["Tornado"] = "Web framework"
        if any("sanic" in s for s in import_names):
            frameworks["Sanic"] = "Async web framework"

        # ORMs / Databases
        if any("sqlalchemy" in s for s in import_names):
            frameworks["SQLAlchemy"] = "ORM"
        if any("django.db" in s or "django" in s and "models" in import_names for s in import_names):
            frameworks["Django ORM"] = "ORM"
        if any("peewee" in s for s in import_names):
            frameworks["Peewee"] = "ORM"
        if any("pony" in s for s in import_names):
            frameworks["PonyORM"] = "ORM"
        if any("tortoise" in s for s in import_names):
            frameworks["Tortoise ORM"] = "Async ORM"
        if any("beanie" in s or "motor" in s for s in import_names):
            frameworks["MongoDB (Motor/Beanie)"] = "NoSQL"
        if any("redis" in s for s in import_names):
            frameworks["Redis"] = "Cache/DB"

        # Testing
        if any("pytest" in s for s in import_names):
            frameworks["pytest"] = "Testing"
        if any("unittest" in s for s in import_names or "unittest" in imports_str):
            frameworks["unittest"] = "Testing"

        # Data Science / ML
        if any("pandas" in s for s in import_names):
            frameworks["pandas"] = "Data analysis"
        if any("numpy" in s for s in import_names):
            frameworks["NumPy"] = "Numerical computing"
        if any("scipy" in s for s in import_names):
            frameworks["SciPy"] = "Scientific computing"
        if any("sklearn" in s or "scikit" in s for s in import_names):
            frameworks["scikit-learn"] = "Machine learning"
        if any("torch" in s or "pytorch" in s for s in import_names):
            frameworks["PyTorch"] = "Deep learning"
        if any("tensorflow" in s or "keras" in s for s in import_names):
            frameworks["TensorFlow/Keras"] = "Deep learning"
        if any("matplotlib" in s for s in import_names):
            frameworks["Matplotlib"] = "Plotting"

        # Async / Task Queues
        if any("celery" in s for s in import_names):
            frameworks["Celery"] = "Task queue"
        if any("rq" in s for s in import_names):
            frameworks["RQ"] = "Task queue"
        if any("asyncio" in s for s in import_names):
            frameworks["asyncio"] = "Async IO"

        # Config / CLI
        if any("click" in s for s in import_names):
            frameworks["Click"] = "CLI framework"
        if any("typer" in s for s in import_names):
            frameworks["Typer"] = "CLI framework"
        if any("argparse" in s for s in import_names):
            frameworks["argparse"] = "CLI parser"
        if any("pydantic" in s for s in import_names):
            frameworks["Pydantic"] = "Data validation"
        if any("dynaconf" in s for s in import_names or "python-decouple" in s for s in import_names):
            frameworks["Settings"] = "Configuration management"

        line_counts = []
        for fw_name, fw_desc in sorted(frameworks.items()):
            line_counts.append(f"- **{fw_name}** — {fw_desc}")

        lines = [f"# Framework Detection: {entry.alias}\n"]
        if line_counts:
            lines.extend(line_counts)
        else:
            lines.append("_No well-known framework detected._")

        lines.append(f"\n**Total:** {len(frameworks)} framework(s) detected")

        return "\n".join(lines)
