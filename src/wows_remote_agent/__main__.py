from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from .app import build_app
from .config import default_config_path, load_settings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the WoWS Remote Agent")
    parser.add_argument("--config", type=Path, default=default_config_path())
    parser.add_argument("--host", help="Override listen host")
    parser.add_argument("--port", type=int, help="Override listen port")
    parser.add_argument("--log-level", default="info")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings(args.config)
    app = build_app(args.config)
    uvicorn.run(
        app,
        host=args.host or settings.listen.host,
        port=args.port or settings.listen.port,
        log_level=args.log_level,
        access_log=False,
    )


if __name__ == "__main__":
    main()
