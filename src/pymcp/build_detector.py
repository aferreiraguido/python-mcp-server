from pathlib import Path
from .python_model import BuildInfo


def detect(project_dir: Path) -> BuildInfo:
    """Detect Python project build system."""
    if has_file(project_dir, "pyproject.toml"):
        info = _check_pyproject_toml(project_dir)
        if info:
            return info
    if has_file(project_dir, "setup.py") or has_file(project_dir, "setup.cfg"):
        return _check_setup(project_dir)
    if has_file(project_dir, "Pipfile"):
        return _check_pipfile(project_dir)
    if has_file(project_dir, "environment.yml") or has_file(project_dir, "environment.yaml"):
        return _check_conda(project_dir)
    if has_file(project_dir, "requirements.txt"):
        return _check_requirements(project_dir)
    return BuildInfo(
        build_type="RAW",
        detail="No build system detected",
        project_dir=project_dir,
    )


def _check_pyproject_toml(project_dir: Path) -> BuildInfo | None:
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            return None

    try:
        with open(project_dir / "pyproject.toml", "rb") as f:
            data = tomllib.load(f)
    except Exception:
        return None

    deps = []
    dev_deps = []
    python_version = None
    build_backend = None

    project = data.get("project", {})
    if project:
        python_version = project.get("requires-python")
        deps = project.get("dependencies", [])
        if isinstance(deps, list):
            deps = [d for d in deps if isinstance(d, str)]
        else:
            deps = []

    build_system = data.get("build-system", {})
    if build_system:
        build_backend = build_system.get("build-backend", "")

    tool = data.get("tool", {})

    tool_poetry = tool.get("poetry", {})
    if tool_poetry:
        deps.extend(tool_poetry.get("dependencies", {}).keys())
        dev_poetry = tool_poetry.get("dev-dependencies", {})
        dev_deps.extend(dev_poetry.keys()) if isinstance(dev_poetry, dict) else None

    tool_uv = tool.get("uv", {})
    tool_pdm = tool.get("pdm", {})
    tool_hatch = tool.get("hatch", {})

    if "poetry" in str(tool):
        build_type = "POETRY"
        detail = "Poetry (pyproject.toml)"
    elif build_backend and "pdm" in str(build_backend).lower():
        build_type = "PDM"
        detail = f"PDM ({build_backend})"
    elif build_backend and "hatch" in str(build_backend).lower():
        build_type = "HATCH"
        detail = f"Hatch ({build_backend})"
    elif "uv" in str(tool):
        build_type = "UV"
        detail = "uv (pyproject.toml)"
    else:
        build_type = "PIP"
        detail = "pip (pyproject.toml)"

    return BuildInfo(
        build_type=build_type,
        detail=detail,
        project_dir=project_dir,
        python_version=python_version,
        dependencies=deps,
        dev_dependencies=dev_deps,
    )


def _check_setup(project_dir: Path) -> BuildInfo:
    return BuildInfo(
        build_type="SETUP",
        detail="setuptools (setup.py/setup.cfg)",
        project_dir=project_dir,
    )


def _check_pipfile(project_dir: Path) -> BuildInfo:
    import configparser
    deps = []
    dev_deps = []
    python_version = None
    try:
        cfg = configparser.ConfigParser()
        cfg.read(project_dir / "Pipfile")
        packages = cfg.get("packages", None, fallback={})
        dev_packages = cfg.get("dev-packages", None, fallback={})
        requires = cfg.get("requires", None, fallback={})
        python_version = requires.get("python_version") if isinstance(requires, dict) else None
        deps = list(packages.keys()) if isinstance(packages, dict) else []
        dev_deps = list(dev_packages.keys()) if isinstance(dev_packages, dict) else []
    except Exception:
        pass
    return BuildInfo(
        build_type="PIPENV",
        detail="Pipenv (Pipfile)",
        project_dir=project_dir,
        python_version=python_version,
        dependencies=deps,
        dev_dependencies=dev_deps,
    )


def _check_conda(project_dir: Path) -> BuildInfo:
    return BuildInfo(
        build_type="CONDA",
        detail="Conda (environment.yml)",
        project_dir=project_dir,
    )


def _check_requirements(project_dir: Path) -> BuildInfo:
    deps = []
    try:
        with open(project_dir / "requirements.txt") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and not line.startswith("-"):
                    deps.append(line)
    except Exception:
        pass
    return BuildInfo(
        build_type="PIP",
        detail="pip (requirements.txt)",
        project_dir=project_dir,
        dependencies=deps,
    )


def has_file(directory: Path, filename: str) -> bool:
    return (directory / filename).exists()
