import argparse
import logging
import os
import sys

from mcp.server.fastmcp import FastMCP

from .project_manager import ProjectManager
from .tools import register_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Python MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse"],
        default=os.environ.get("PYMCP_TRANSPORT", "stdio"),
        help="Transport protocol (stdio or sse)",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("PYMCP_HOST", "127.0.0.1"),
        help="Host for SSE transport",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PYMCP_PORT", "8000")),
        help="Port for SSE transport",
    )
    args = parser.parse_args()

    _setup_logging()

    mcp = FastMCP("python-mcp-server", host=args.host, port=args.port)
    manager = ProjectManager()

    register_all(mcp, manager)

    logger = logging.getLogger(__name__)
    logger.info(
        f"MCP server starting (python-mcp-server v1.0.2) with transport={args.transport}."
    )

    if args.transport == "sse":
        mcp.run(transport="sse")
    else:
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
