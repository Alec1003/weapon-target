from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Optional

from mcp.server.fastmcp import FastMCP

from wta_core import Algorithm, AlgorithmConfig, ProblemInstance, summarize_results


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"

mcp = FastMCP("weapon-target-assignment")


@mcp.tool()
def list_instances() -> List[str]:
    """List available legacy instance files under data/."""
    if not DATA_DIR.exists():
        return []
    return sorted([path.name for path in DATA_DIR.iterdir() if path.is_file()])


@mcp.tool()
def run_experiment(
    problem: dict,
    ga: Optional[dict] = None,
    write_results: bool = True,
) -> dict:
    """Run one JSON-driven WTA experiment and return the best result."""
    problem_instance = ProblemInstance.from_dict(problem)
    config = AlgorithmConfig.from_dict(ga)
    algo = Algorithm(config=config, problem=problem_instance, results_dir=RESULTS_DIR)
    return algo.run(write_results=write_results)


@mcp.tool()
def summarize_instance(instance: int) -> dict:
    """Summarize matching legacy experiment files for a given instance index."""
    return summarize_results(RESULTS_DIR, instance)


def _normalize_path(path: str) -> str:
    return path if path.startswith("/") else f"/{path}"


def _parse_server_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="Server transport mode.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host for HTTP-based transports.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for HTTP-based transports.",
    )
    parser.add_argument(
        "--path",
        help=(
            "Endpoint path for HTTP-based transports. "
            "For streamable-http defaults to /mcp; for sse defaults to /sse."
        ),
    )
    parser.add_argument(
        "--mount-path",
        default="/",
        help="ASGI mount path for SSE transport.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_server_args()

    if args.transport != "stdio":
        mcp.settings.host = args.host
        mcp.settings.port = args.port

    if args.path:
        normalized = _normalize_path(args.path)
        if args.transport == "streamable-http":
            mcp.settings.streamable_http_path = normalized
        elif args.transport == "sse":
            mcp.settings.sse_path = normalized

    mount_path = args.mount_path if args.transport == "sse" else None
    mcp.run(transport=args.transport, mount_path=mount_path)
