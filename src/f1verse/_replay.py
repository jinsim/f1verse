# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim

"""Render a standalone, offline lap chart. Only the tutorial is synthetic."""
from __future__ import annotations

import html
import json
from collections import Counter
from importlib.resources import files

from ._json import jsonsafe
from ._version import __version__


def _asset(name: str) -> str:
    return files("f1verse").joinpath("viewer").joinpath(name).read_text(encoding="utf-8")


def _demo() -> dict:
    """A six-car example constructed offline. No feed rows or real drivers."""
    grid = "FOX KIM RAY SOL VALE JET".split()
    # Each row changes the order at the start of this lap.
    changes = {
        3: "FOX KIM SOL RAY VALE JET",
        5: "FOX KIM SOL VALE RAY JET",
        6: "KIM SOL VALE FOX RAY JET",
        7: "SOL VALE FOX KIM RAY JET",
        9: "VALE FOX KIM RAY SOL JET",
        10: "FOX KIM VALE RAY SOL JET",
        12: "FOX VALE KIM SOL RAY JET",
        15: "FOX VALE SOL KIM JET RAY",
        16: "VALE SOL KIM FOX JET RAY",
        17: "SOL VALE FOX KIM JET RAY",
        18: "SOL VALE FOX JET KIM RAY",
        20: "VALE SOL FOX KIM JET RAY",
        22: "VALE FOX SOL KIM JET RAY",
    }
    order = {}
    current = grid
    for lap in range(1, 25):
        if lap in changes:
            current = changes[lap].split()
        order[lap] = current
    stops = {"FOX": [5, 15], "KIM": [6, 17], "SOL": [8], "VALE": [9, 16],
             "RAY": [7, 14], "JET": [8, 15]}
    stints = {}
    for driver, laps in stops.items():
        stints[driver] = [{"from": a + 1, "to": b, "compound": compound}
                          for a, b, compound in zip([0] + laps, laps + [24],
                                                    ["MEDIUM", "HARD", "SOFT"])]
    return {"demo": True, "name": "Harbour Circuit", "state": "Fictional demo",
            "laps": 24, "order": order, "stints": stints, "focus": "VALE",
            "initial": 16, "cautions": [[13, 14]], "reds": [],
            "events": [{"lap": lap, "title": title} for lap, title in (
                (5, "Fox pits from the lead"), (9, "Vale leads and pits"),
                (13, "Safety car"), (16, "Vale takes the lead"),
                (17, "Sol moves ahead"), (20, "Vale retakes the lead"))],
            "warnings": [], "results": []}


def _race_data(race) -> dict:
    if getattr(race, "KIND", None) != "Race":
        raise TypeError("replay_html needs a modern Race or Sprint from load_session")
    story = race.story()
    event = story["event"]
    quality = race.quality_report()
    # The observable is the start of this lap. Shared start timestamps
    # (especially on lap one) do not establish a ranking between cars.
    starts = {}
    for row in race.laps:
        if row.get("date_start"):
            starts.setdefault(row["lap_number"], []).append(row["date_start"])
    order = {}
    for lap, drivers in race._order().items():
        times = sorted(starts[lap])
        counts = Counter(times)
        duplicates = Counter(drivers)
        order[lap] = [abbr if counts[t] == duplicates[abbr] == 1 else None
                      for abbr, t in zip(drivers, times)]
    usable = [lap for lap, cars in order.items() if any(cars)]
    if not usable:
        raise ValueError("no distinct lap starts available for this session")
    moments = [{"lap": e["lap"], "title": e["title"]} for e in story["timeline"]
               if e.get("lap") and e.get("kind_of_claim") != "conflicting"]
    flags = story["interruptions"]
    return jsonsafe({
        "demo": False, "name": f'{event["year"]} {event["name"]} · {event["session"]}',
        "state": quality["state"], "publishable": quality["publishable"],
        "sources": story["sources"], "generated": quality["generated_at"],
        "warnings": quality["warnings"], "results": story["results"],
        "laps": max(event["total_laps"], max(usable)), "order": order,
        "initial": min((lap for lap in usable if order[lap][0]), default=min(usable)),
        "stints": story["stints"], "events": moments,
        "cautions": flags["sc_vsc_bands"], "reds": flags["red_flag_laps"],
    })


def _fragment(data: dict) -> str:
    # HTML's script tokenizer recognises closing tags even inside JSON strings.
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return _asset("replay.html").replace("{{payload}}", encoded)


def _document(data: dict) -> str:
    title = html.escape(data["name"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{title} · f1verse</title>
<style>{_asset("replay.css")}</style></head>
<body class="fv-file"><main>
<h1>f1verse <span>Race replay</span></h1>
{_fragment(data)}
<footer>f1verse {__version__} · Local snapshot · Unofficial fan project</footer>
</main><script>{_asset("replay.js")}</script></body></html>"""


def replay_html(race) -> str:
    """Return a self-contained interactive HTML report for a loaded modern race.

    The chart shows the observed order at lap starts, omitting ambiguous
    timestamps. Results and quality warnings are kept separate. Save locally
    as UTF-8. No server, remote scripts or additional data requests are needed.
    """
    return _document(_race_data(race))
