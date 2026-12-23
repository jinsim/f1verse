# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

"""Compare two drivers using Jolpica's standings and Grand Prix winners."""

import argparse
from decimal import Decimal

import f1verse


def resolve_driver(query, names, standings):
    """Prefer the stable driver ID when a name or abbreviation overlaps."""
    key = query.strip().casefold()
    ids = [driver_id for driver_id in names if driver_id.casefold() == key]
    if not ids and key:
        ids = sorted(
            {driver_id for driver_id, name in names.items() if name and name.casefold() == key}
            | {row["id"] for row in standings if row["abbr"].casefold() == key}
        )
    if len(ids) == 1:
        return ids[0]
    if ids:
        raise ValueError(f"{query!r} matches several drivers. Use a driver ID ({', '.join(ids)}).")
    available = ", ".join(sorted(names)) or "none in the available data"
    raise ValueError(f"Driver {query!r} is absent from this recap. Driver IDs available: {available}.")


def comparison(recap, first, second):
    """Build a report from the public season recap without making any requests."""
    standings = recap["drivers"]["standings"]
    classified = [race for race in recap["races"] if race["status"] == "classified"]
    names = {
        winner["driver_id"]: winner["driver"]
        for race in classified
        for winner in race["winners"]
    }
    for row in standings:
        names[row["id"]] = row["full_name"] or names.get(row["id"])

    drivers = [resolve_driver(query, names, standings) for query in (first, second)]
    if drivers[0] == drivers[1]:
        raise ValueError(f"Both selections refer to {drivers[0]}. Choose two different drivers.")

    coverage = recap["coverage"]
    sources = ", ".join(f"{name} {feed['status']}" for name, feed in coverage["sources"].items())
    standings_round = recap["drivers"]["round"]
    lines = [
        f"{recap['year']} season — {recap['status']}",
        f"Grand Prix coverage: {coverage['classified_rounds']}/{coverage['calendar_rounds']} classified",
        f"Driver standings round: {standings_round if standings_round is not None else 'unavailable'}",
        f"Source coverage ({coverage['source']}): {sources}",
    ]
    for key, label in (("missing_result_rounds", "Missing results"),
                       ("unmatched_result_rounds", "Unmatched results"),
                       ("standings_round_mismatches", "Standings round mismatches")):
        if coverage[key]:
            lines.append(f"{label}: {', '.join(map(str, coverage[key]))}")

    points = []
    for driver_id in drivers:
        # A duplicate source row leaves the standing ambiguous.
        matches = [row for row in standings if row["id"] == driver_id]
        row = matches[0] if len(matches) == 1 else {}
        position = row.get("position_text") or row.get("position")
        score = row.get("points")
        points.append(score)
        lines.extend([
            "",
            f"{names[driver_id] or driver_id} ({driver_id})",
            f"  Championship position: {position if position is not None else 'unavailable'}",
            f"  Championship points: {score if score is not None else 'unavailable'}",
        ])
        wins = []
        for race in classified:
            winners = {winner["driver_id"] for winner in race["winners"]}
            if driver_id in winners:
                shared = " (shared win)" if len(winners) > 1 else ""
                wins.append(f"    R{race['round']} {race['race']}{shared}")
        if classified:
            lines.append(f"  Grand Prix wins in covered rounds: {len(wins)}")
            lines.extend(wins)
        else:
            lines.append("  Grand Prix wins: unavailable")

    if None in points or coverage["sources"]["drivers"]["status"] == "invalid_response":
        margin = "unavailable"
    else:
        difference = Decimal(str(points[0])) - Decimal(str(points[1]))
        if difference == 0:
            margin = "0 (tied on points)"
        else:
            leader = drivers[0] if difference > 0 else drivers[1]
            margin = f"{abs(difference).normalize():f} points to {names[leader] or leader}"
    lines.extend(["", f"Championship points margin: {margin}"])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("year", type=int, help="season from 1950 onwards")
    parser.add_argument("first", metavar="DRIVER", help="Jolpica ID, full name or abbreviation")
    parser.add_argument("second", metavar="DRIVER", help="Jolpica ID, full name or abbreviation")
    args = parser.parse_args(argv)
    try:
        report = comparison(f1verse.season_recap(args.year), args.first, args.second)
    except ValueError as exc:
        parser.error(str(exc))
    print(report)


if __name__ == "__main__":
    main()
