"""Command-line entry point for the single-user reader."""

import argparse
from pathlib import Path

import uvicorn

from . import __version__
from .app import create_app


def main():
    parser = argparse.ArgumentParser(description="Read seven days of news on this computer.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--port", type=int, default=8765)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--offline", action="store_true", help="Disable all feed requests")
    options.add_argument("--sources", type=Path, help="Local JSON file of public HTTPS feeds")
    parser.add_argument("--cache", type=Path, help="Path to the local SQLite feed cache")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port from 1 through 65535.")
    try:
        application = create_app(sources=args.sources, db_path=args.cache, offline=args.offline)
    except ValueError as exc:
        parser.error(str(exc))
    uvicorn.run(
        application, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False
    )


if __name__ == "__main__":
    main()
