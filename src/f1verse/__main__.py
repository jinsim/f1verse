# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim

"""Build a local race replay with python -m f1verse."""
from __future__ import annotations

import argparse
from pathlib import Path

from . import load, replay_html
from ._replay import _demo, _document


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m f1verse",
                                     description="Create a local, interactive lap chart.")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="write a fictional race example offline")
    replay = commands.add_parser("replay", help="fetch a Grand Prix and render its lap chart")
    replay.add_argument("year", type=int, help="season from 2023 onwards")
    replay.add_argument("round", type=int, help="Grand Prix round, starting at 1")
    for command in (demo, replay):
        command.add_argument("-o", "--output", type=Path, help="new .html file to write")
    args = parser.parse_args(argv)
    example = args.command == "demo"
    default = "demo.html" if example else f"race-{args.year}-{args.round}.html"
    target = args.output or Path(default)
    if target.suffix.lower() != ".html":
        parser.error("output must be an .html file")
    if target.exists():
        parser.error(f"{target} already exists. Use -o to choose another name.")
    if not example and (not 2023 <= args.year <= 9999 or args.round < 1):
        parser.error("replay needs a season from 2023 onward and a positive round number")
    try:
        content = _document(_demo()) if example else replay_html(load(args.year, args.round))
        with target.open("x", encoding="utf-8") as output:
            output.write(content)
    except (OSError, LookupError, RuntimeError, ValueError) as exc:
        parser.error(f"could not create replay for {default}: {exc}")
    print(f"Open {target.resolve().as_uri()} in a browser.")


if __name__ == "__main__":
    main()
