# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

"""Careers, records and milestones — the "what does this mean historically"
layer that live timing cannot provide.

Backed by Jolpica (Ergast successor, 1950 → today).
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from math import isfinite

from . import http
from ._json import jsonsafe
from .schedule import FINAL_HOURS
from .sources import jolpica


def _results(driver_id: str) -> list:
    return jolpica.paged(f"drivers/{driver_id}/results", "RaceTable", "Races",
                         ttl=http.TTL_STANDINGS)


def career(driver_id: str) -> dict:
    """Full career summary for a driver id (e.g. ``'max_verstappen'``)."""
    races = _results(driver_id)
    fin = [r["Results"][0] for r in races]
    starts = [f for f in fin if jolpica._started(f)]
    pos = [int(f["position"]) for f in starts
           if f["position"].isdigit() and str(f.get("positionText", f["position"])).isdigit()]
    info = races[0]["Results"][0]["Driver"] if races else {}
    return jsonsafe({
        "driver": {"id": driver_id, "given": info.get("givenName"),
                   "family": info.get("familyName"),
                   "code": info.get("code"),
                   "born": info.get("dateOfBirth"),
                   "nationality": info.get("nationality")},
        "starts": len(starts),
        "wins": sum(1 for p in pos if p == 1),
        "podiums": sum(1 for p in pos if p <= 3),
        "points_finishes": sum(1 for f in fin if float(f.get("points", 0)) > 0),
        "poles": sum(1 for f in fin if f.get("grid") == "1"),
        "dnfs": sum(1 for f in starts if not jolpica._finished(f)),
        "total_points": round(sum(float(f.get("points", 0)) for f in fin), 1),
        "best_finish": min(pos) if pos else None,
        "seasons": sorted({r["season"] for r in races}),
        "teams": [t for t, _ in Counter(
            f["Constructor"]["name"] for f in fin).most_common()],
    })


def milestones(driver_id: str, thresholds=(50, 100, 150, 200, 250, 300)) -> list:
    """Round numbers a driver is approaching — the "one win from N" hooks
    that make a race preview worth reading."""
    c = career(driver_id)
    out = []
    for label, value in (("starts", c["starts"]), ("wins", c["wins"]),
                         ("podiums", c["podiums"]), ("poles", c["poles"])):
        for t in thresholds:
            if 0 < t - value <= 3:
                out.append({"stat": label, "current": value, "target": t,
                            "remaining": t - value})
    return jsonsafe(out)


def circuit_history(circuit_id: str, last: int = 10) -> dict:
    """Winners, pole-to-win conversion and podium regulars at a circuit."""
    wins = jolpica.paged(f"circuits/{circuit_id}/results/1", "RaceTable", "Races")
    # qualifying rows use a different key than race results (Ergast schema)
    poles = {}
    for r in jolpica.paged(f"circuits/{circuit_id}/qualifying/1",
                           "RaceTable", "Races"):
        rows = r.get("QualifyingResults") or r.get("Results") or []
        if rows:
            poles[r["season"]] = rows[0]["Driver"]["driverId"]
    rows = []
    for r in wins[-last:]:
        w = r["Results"][0]
        rows.append({"season": r["season"], "race": r["raceName"],
                     "winner": w["Driver"]["familyName"],
                     "winner_id": w["Driver"]["driverId"],
                     "constructor": w["Constructor"]["name"],
                     "from_grid": int(w["grid"]) if w["grid"].isdigit() else None,
                     "from_pole": poles.get(r["season"]) == w["Driver"]["driverId"]})
    conv = [r for r in rows if r["from_pole"] is not None]
    return jsonsafe({
        "circuit_id": circuit_id,
        "races_held": len(wins),
        "recent": rows,
        "pole_to_win_rate": (round(sum(r["from_pole"] for r in conv) / len(conv), 3)
                             if conv else None),
        "most_wins": Counter(r["Results"][0]["Driver"]["familyName"]
                             for r in wins).most_common(5),
    })


def _full_name(who: dict) -> str | None:
    return (f"{who.get('givenName', '')} {who.get('familyName', '')}".strip()
            or who.get("name"))


def _standing(row: dict, who: dict) -> dict:
    return {"position": int(row["position"]) if row.get("position") else None,
            "name": who.get("code") or who.get("name"),
            "full_name": _full_name(who),
            "points": float(row["points"]), "wins": int(row["wins"])}


def standings(year: int, kind: str = "driver") -> dict | list:
    """Championship standings after the latest completed round."""
    tbl = "DriverStandings" if kind == "driver" else "ConstructorStandings"
    d = jolpica.get(f"{year}/{kind}Standings")
    lists = d["StandingsTable"]["StandingsLists"]
    if not lists:
        return []
    who = "Driver" if kind == "driver" else "Constructor"
    rows = [_standing(row, row[who]) for row in lists[0][tbl]]
    return jsonsafe({"round": int(lists[0]["round"]), "standings": rows})


def _recap_feed(path, table, group, ttl, *, entries=None):
    """Read a Jolpica endpoint, counting the rows inside a paginated group."""
    groups, pages, count, total = [], [], 0, None
    for _ in range(10):
        params = {"limit": 100, "offset": count}
        try:
            data = jolpica.get(path, ttl=ttl, **params)
            page = data[table][group]
            size = sum(len(row[entries]) for row in page) if entries else len(page)
            total = int(data["total"])
        except (OSError, http.BudgetExhausted, http.SourceUnavailable):
            failure = "unavailable"
        except (KeyError, TypeError, ValueError):
            failure = "invalid_response"
        else:
            failure = None
        meta = http.entry_meta(f"{jolpica.BASE}{path}.json", params)
        pages.append({"url": meta["url"], "fetched_at": meta["fetched_at"],
                      "access": meta["access"], "stale_on_error": meta["stale_on_error"]})
        if failure:
            break
        groups.extend(page)
        count += size
        if count >= total or not size:
            break
    status = failure or ("stale" if any(p["stale_on_error"] for p in pages) else
                         "partial" if count != total else
                         "available" if groups else "empty")
    return groups, {"status": status, "rows": count, "total": total, "pages": pages}


def _recap_standings(groups, who):
    rounds = {int(group["round"]) for group in groups}
    rnd = max(rounds, default=None)
    rows = []
    for group in groups:
        if int(group["round"]) != rnd:
            continue
        for row in group[f"{who}Standings"]:
            identity = row[who]
            entry = {**_standing(row, identity), "id": identity[f"{who.lower()}Id"],
                     "position_text": row.get("positionText")}
            if who == "Driver":
                entry["abbr"] = identity.get("code") or identity["familyName"][:3].upper()
            rows.append(entry)
    # Preserve the source order, including its countback and unranked entries.
    leaders = [row for row in rows if row["position"] == 1]
    leader = leaders[0] if len(leaders) == 1 else None
    runner_up = next((row for row in rows if row["position"] == 2), None)
    consistent = not groups or (
        len(rounds) == 1 and leader is not None
        and len({row["id"] for row in rows}) == len(rows)
        and all(isfinite(row["points"]) for row in rows)
        and all(row["points"] <= leader["points"] for row in rows
                if row["position"] is not None)
    )
    for row in rows:
        row["gap_to_leader_points"] = (round(leader["points"] - row["points"], 6)
                                       if consistent and row["position"] is not None else None)
    return {"round": rnd, "standings": rows,
            "margin_points": runner_up["gap_to_leader_points"] if runner_up else None}, consistent


def _race_key(row):
    return int(row["round"]), row["date"], row["Circuit"]["circuitId"]


def _recap_races(calendar, results, now):
    by_race = {}
    for result in results:
        winners = by_race.setdefault(_race_key(result), [])
        for row in result["Results"]:
            winners.append({"driver_id": row["Driver"]["driverId"],
                            "driver": _full_name(row["Driver"]),
                            "constructor_id": row["Constructor"]["constructorId"],
                            "constructor": row["Constructor"]["name"]})
    races = []
    for row in sorted(calendar, key=lambda row: int(row["round"])):
        rnd, day, circuit = _race_key(row)
        race_day = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
        settled = now - race_day >= timedelta(days=1, hours=FINAL_HOURS)
        winners = by_race.pop((rnd, day, circuit), [])
        status = ("scheduled" if race_day > now else "classified" if winners else
                  "missing_result" if settled else "awaiting_result")
        races.append({"round": rnd, "race": row["raceName"], "date": day,
                      "circuit_id": circuit, "status": status, "winners": winners,
                      "finality_window_elapsed": settled})
    return races, sorted({key[0] for key in by_race})


def season_recap(year: int) -> dict:
    """Grand Prix winners and both championship tables, from 1950 onward.

    ``status='complete'`` means all rounds in Jolpica's calendar have a
    matching winner, the applicable tables cover the finale, and the finality
    window has elapsed. Jolpica gives the scheduled race date, so the 72-hour
    window starts at the end of that UTC date. Subsequent revisions can still
    change the source. The constructors' championship begins in 1958.

    Otherwise use the per-race statuses, table rounds, and coverage to tell
    scheduled races apart from missing results and compare tables as of their
    own rounds. Standings come from the source, including its countback and
    points adjustments. Winners exclude sprints and include shared drives.
    """
    if not isinstance(year, int) or not 1950 <= year <= 9999:
        raise ValueError("year must be an integer from 1950 through 9999")
    now = datetime.now(timezone.utc)
    calendar, calendar_source = _recap_feed(f"{year}/races", "RaceTable", "Races",
                                            http.TTL_SCHEDULE)
    results, results_source = _recap_feed(f"{year}/results/1", "RaceTable", "Races",
                                         http.TTL_STANDINGS, entries="Results")
    boards, sources = {}, {"calendar": calendar_source, "results": results_source}
    for name, who, applies in (("drivers", "Driver", True),
                               ("constructors", "Constructor", year >= 1958)):
        groups, source = [], {"status": "not_applicable", "rows": 0,
                              "total": None, "pages": []}
        if applies:
            groups, source = _recap_feed(f"{year}/{who.lower()}Standings",
                                        "StandingsTable", "StandingsLists",
                                        http.TTL_STANDINGS, entries=f"{who}Standings")
        try:
            boards[name], consistent = _recap_standings(groups, who)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid Jolpica {name} standings for {year}: {exc}") from exc
        if not consistent:
            source["status"] = "invalid_response"
        sources[name] = source
    try:
        races, unmatched = _recap_races(calendar, results, now)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"invalid Jolpica races or results for {year}: {exc}") from exc

    classified = [r["round"] for r in races if r["status"] == "classified"]
    missing = [r["round"] for r in races if r["status"] == "missing_result"]
    latest_round = max(classified, default=None)
    mismatched = [name for name, board in boards.items()
                  if sources[name]["status"] != "not_applicable" and board["round"] != latest_round]
    calendar_contiguous = ([r["round"] for r in races] == list(range(1, len(races) + 1))
                           if races else None)
    incomplete = (missing or unmatched or mismatched or not calendar_contiguous
                  or any(s["status"] not in {"available", "empty", "not_applicable"}
                         for s in sources.values()))
    if not races:
        status = "unavailable"
    elif incomplete:
        status = "incomplete"
    elif all(r["status"] == "scheduled" for r in races):
        status = "scheduled"
    elif any(r["status"] == "scheduled" for r in races):
        status = "in_progress"
    elif any(not r["finality_window_elapsed"] for r in races):
        status = "provisional"
    else:
        status = "complete"
    return jsonsafe({"year": year, "status": status, "races": races, **boards,
                     "coverage": {"source": "jolpica", "sources": sources,
                                  "calendar_rounds": len(races), "classified_rounds": len(classified),
                                  "calendar_rounds_contiguous": calendar_contiguous,
                                  "missing_result_rounds": missing, "unmatched_result_rounds": unmatched,
                                  "standings_round_mismatches": mismatched}})


def _final_driver_table(year: int) -> dict | None:
    """Keep the live leader out of historical comparisons until the finale."""
    current = datetime.now(timezone.utc).year
    if year > current:
        return None
    if year == current:
        recap = season_recap(year)
        return recap["drivers"] if recap["status"] == "complete" else None
    return standings(year) or None


def title_margins(first: int = 1958, last: int | None = None,
                  top: int = 15) -> list:
    """Every championship, ranked by how close it finished.

    The margin is the points gap between first and second at the final
    round — the one number that says whether a season went down to the
    wire. Because points systems changed repeatedly, the gap is also
    expressed relative to what a win was worth that year, which is the
    only way seasons decades apart compare honestly: two points in 1958
    is a quarter of a win, compared with 0.08 of a win in 2025.

    Seasons before 1958 are excluded by default — the constructors' title
    did not exist and shared drives make second place ambiguous.
    """
    last = last or datetime.now(timezone.utc).year
    rows = []
    for year in range(first, last + 1):
        try:
            table = _final_driver_table(year)
        except Exception:
            continue
        board = (table or {}).get("standings") or []
        if len(board) < 2:
            continue
        champ, runner = board[0], board[1]
        win_value = 8 if year < 1961 else 9 if year < 1991 else \
            10 if year < 2010 else 25
        margin = round(champ["points"] - runner["points"], 2)
        rows.append({
            "year": year, "rounds": table.get("round"),
            "champion": champ["name"], "champion_points": champ["points"],
            "runner_up": runner["name"], "runner_up_points": runner["points"],
            "margin": margin,
            "margin_in_wins": round(margin / win_value, 3),
            "win_worth": win_value,
        })
    rows.sort(key=lambda r: (r["margin_in_wins"], r["margin"]))
    return jsonsafe(rows[:top])


def season_shape(year: int, top_n: int = 5) -> dict:
    """Track the latest contenders through each scored round.

    Keep the standings order on ties. A missing checkpoint leaves a hole in
    the series and cannot establish a lead change. Only a complete recap
    supports a final margin, even when all earlier checkpoints are available.
    """
    recap = season_recap(year)
    latest = recap["drivers"]
    through = latest["round"] or 0
    if through < 0 or through > recap["coverage"]["calendar_rounds"]:
        # Never fan out requests using an unverified source round.
        through = 0
    selected = [r for r in latest["standings"] if r["position"] is not None][:top_n]
    points = {r["id"]: [] for r in selected}
    leaders, changes, missing = [], [], []
    previous = None
    for rnd in range(1, through + 1):
        if rnd == through:
            board = latest
            valid = recap["coverage"]["sources"]["drivers"]["status"] == "available"
        else:
            groups, source = _recap_feed(f"{year}/{rnd}/driverStandings", "StandingsTable",
                                         "StandingsLists", http.TTL_STANDINGS,
                                         entries="DriverStandings")
            try:
                board, valid = _recap_standings(groups, "Driver")
            except (KeyError, TypeError, ValueError):
                board, valid = {}, False
            valid = valid and source["status"] == "available" and board["round"] == rnd
        rows = board["standings"] if valid else []
        leader = next((r for r in rows if r["position"] == 1), None)
        if not leader:
            missing.append(rnd)
        elif previous and previous["id"] != leader["id"]:
            changes.append({"round": rnd, "from": previous["abbr"], "to": leader["abbr"]})
        leaders.append(leader["abbr"] if leader else None)
        previous = leader
        current = {r["id"]: r["points"] for r in rows}
        for driver_id, series in points.items():
            series.append(current.get(driver_id))

    return jsonsafe({
        "year": year, "rounds": through,
        "contenders": [{"abbr": r["abbr"], "driver_id": r["id"],
                        "points": points[r["id"]]} for r in selected],
        "leader_by_round": leaders, "lead_changes": changes,
        "final_margin": latest["margin_points"] if recap["status"] == "complete" else None,
        "coverage": {"season_status": recap["status"], "missing_rounds": missing,
                     "standings_round": latest["round"]},
    })
