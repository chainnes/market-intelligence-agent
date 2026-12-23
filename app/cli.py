"""Command-line entry points for the pipeline and local server."""

from __future__ import annotations

import argparse
import json

import uvicorn

from app.analysis.pipeline import run_pipeline
from app.config import host, port
from app.db import init_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Market Intelligence Agent")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Collect sample signals and generate briefs")
    run_parser.add_argument("--mode", default=None, help="offline, openai, ollama, or auto")

    sub.add_parser("serve", help="Start the API and dashboard")
    sub.add_parser("init-db", help="Create the SQLite schema")

    args = parser.parse_args()
    if args.command == "init-db":
        init_db()
        print("SQLite schema is ready.")
        return
    if args.command == "run":
        result = run_pipeline(mode=args.mode)
        print(json.dumps(result["run"], indent=2))
        return
    uvicorn.run("app.main:app", host=host(), port=port(), reload=False)


if __name__ == "__main__":
    main()
