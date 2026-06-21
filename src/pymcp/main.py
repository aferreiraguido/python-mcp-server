import logging
import os
import sys

from mcp.server.fastmcp import FastMCP

from .project_manager import ProjectManager
from .tools import register_all


def main() -> None:
    _setup_logging()

    mcp = FastMCP("python-mcp-server")
    manager = ProjectManager()

    register_all(mcp, manager)

    logging.getLogger(__name__).info(
        "MCP server started (python-mcp-server v1.0.2)."
    )

    mcp.run(transport="stdio")


def _setup_logging() -> None:
    log_file = os.environ.get(
        "PYMCP_LOG_FILE",
        os.path.join("/tmp", "python_mcp_server.log"),
    )
    level = os.environ.get("PYMCP_LOG_LEVEL", "INFO").upper()

    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(asctime)s.%(msecs)03d %(levelname)-5s %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stderr),
        ],
    )

    logging.getLogger("mcp.server.lowlevel").setLevel(logging.WARNING)


if __name__ == "__main__":
    main()
