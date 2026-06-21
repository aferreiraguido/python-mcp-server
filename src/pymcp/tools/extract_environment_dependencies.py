import logging
import re
from pathlib import Path

from ..analyzer_utils import get_py_files, get_rel_path

logger = logging.getLogger(__name__)

_ENVIRON_PATTERNS = [
    re.compile(r"""os\.environ\.get\s*\(\s*['"](\w+)['"]"""),
    re.compile(r"""os\.environ\s*\[\s*['"](\w+)['"]\s*\]"""),
    re.compile(r"""os\.getenv\s*\(\s*['"](\w+)['"]"""),
    re.compile(r"""environ\.get\s*\(\s*['"](\w+)['"]"""),
    re.compile(r"""environ\s*\[\s*['"](\w+)['"]\]"""),
    re.compile(r"""getenv\s*\(\s*['"](\w+)['"]"""),
]

_CONFIG_FILE_PATTERNS = [
    re.compile(r"""['"](.+\.ya?ml)['"]""", re.IGNORECASE),
    re.compile(r"""['"](.+\.toml)['"]""", re.IGNORECASE),
    re.compile(r"""['"](.+\.json)['"]""", re.IGNORECASE),
    re.compile(r"""['"](.+\.ini)['"]""", re.IGNORECASE),
    re.compile(r"""['"](.+\.env)['"]""", re.IGNORECASE),
    re.compile(r"""['"](.+\.cfg)['"]""", re.IGNORECASE),
]

_STANDARD_ENV_VARS = {
    "PYTHON_ENV", "ENVIRONMENT", "APP_ENV", "STAGE",
    "APP_ENVIRONMENT", "APP_MODE", "FLASK_ENV",
    "FLASK_DEBUG", "DJANGO_SETTINGS_MODULE",
    "DATABASE_URL", "DB_URL", "DATABASE_URI",
    "REDIS_URL", "REDIS_URI", "CELERY_BROKER_URL",
    "SECRET_KEY", "API_KEY", "API_TOKEN",
    "LOG_LEVEL", "LOG_FILE", "PYMCP_LOG_FILE",
    "PYMCP_LOG_LEVEL", "DEBUG", "HOST", "PORT",
    "SERVER_NAME", "SERVER_PORT", "HOME",
    "PYTHONPATH", "PATH", "USER", "LANG",
    "TZ", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
}


def register(mcp, manager):

    @mcp.tool(
        name="extract_environment_dependencies",
        description="Extracts all environment variable reads, config file loads, and Pydantic Field(env=...) patterns from the project.",
    )
    def extract_environment_dependencies(name: str) -> str:
        entry = manager.find(name)
        if not entry:
            return f"ERROR: NOT_FOUND - No project '{name}'"

        lines = [f"# Environment Dependencies: {entry.alias}\n"]
        project_dir = entry.project_dir
        all_py = get_py_files(project_dir)

        env_refs: dict[str, list[dict]] = {}
        config_files: set[str] = set()
        pydantic_env_fields: list[dict] = []
        dotenv_refs: list[dict] = []

        for py_file in all_py:
            if "/." in str(py_file) or ".egg-info" in str(py_file):
                continue
            rel = get_rel_path(py_file, project_dir)
            try:
                source = py_file.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            for pattern in _ENVIRON_PATTERNS:
                for m in pattern.finditer(source):
                    var_name = m.group(1)
                    if var_name not in env_refs:
                        env_refs[var_name] = []
                    env_refs[var_name].append({
                        "file": rel,
                        "match": m.group(0)[:80],
                        "line": source[:m.start()].count("\n") + 1,
                    })

            for pattern in _CONFIG_FILE_PATTERNS:
                for m in pattern.finditer(source):
                    config_files.add(m.group(1))

            for m in re.finditer(r"""load_dotenv\s*\(\s*['"]([^'"]+)['"]""", source):
                dotenv_refs.append({
                    "file": rel,
                    "path": m.group(1),
                    "line": source[:m.start()].count("\n") + 1,
                })

            for m in re.finditer(r"""Field\(\s*[^)]*env\s*=\s*['"]([^'"]+)['"]""", source):
                pydantic_env_fields.append({
                    "file": rel,
                    "env_var": m.group(1),
                    "line": source[:m.start()].count("\n") + 1,
                })

        if env_refs:
            lines.append(f"## Environment Variables Read ({len(env_refs)} unique)\n")
            lines.append("| Variable | References | Default? | Standard? |")
            lines.append("|----------|------------|----------|-----------|")
            for var_name in sorted(env_refs.keys()):
                refs = env_refs[var_name]
                has_default = any(
                    ".get(" in r["match"] and "," in r["match"]
                    for r in refs
                )
                is_standard = var_name in _STANDARD_ENV_VARS
                dfl = "Yes" if has_default else "No"
                std = "Yes" if is_standard else "No"
                locations = ", ".join(f"{r['file']}:{r['line']}" for r in refs[:3])
                if len(refs) > 3:
                    locations += f" ... +{len(refs)-3} more"
                lines.append(f"| `{var_name}` | {locations} | {dfl} | {std} |")
        else:
            lines.append("## Environment Variables\n_No environment variable reads detected._\n")

        if pydantic_env_fields:
            lines.append(f"\n## Pydantic Field(env=...) ({len(pydantic_env_fields)})\n")
            for pf in pydantic_env_fields:
                lines.append(f"- `{pf['env_var']}` in `{pf['file']}:{pf['line']}`")

        if dotenv_refs:
            lines.append(f"\n## .env File Loads ({len(dotenv_refs)})\n")
            for dr in dotenv_refs:
                lines.append(f"- `{dr['path']}` loaded in `{dr['file']}:{dr['line']}`")

        if config_files:
            lines.append(f"\n## Config Files Referenced ({len(config_files)})\n")
            for cf in sorted(config_files):
                lines.append(f"- `{cf}`")

        if not env_refs and not pydantic_env_fields and not dotenv_refs and not config_files:
            lines.append("\n_No external configuration dependencies detected._")

        lines.append(f"\n---\n**Summary:** {len(env_refs)} env var(s), {len(pydantic_env_fields)} Pydantic env field(s), {len(config_files)} config file(s)")
        return "\n".join(lines)
