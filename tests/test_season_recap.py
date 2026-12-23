# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

import json
import os
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import pytest

import f1verse
from f1verse import history, http


def _driver(driver_id, code):
    return {"driverId": driver_id, "code": code, "givenName": "Example", "familyName": code}


FIRST = _driver("first", "ONE")
SECOND = _driver("second", "TWO")
TEAM = {"constructorId": "example", "name": "Example Racing"}
RIVAL = {"constructorId": "rival", "name": "Rival Racing"}


def _race(round, day, winners=None):
    row = {"round": str(round), "date": day, "raceName": f"Grand Prix {round}",
           "Circuit": {"circuitId": f"venue-{round}"}}
    if winners is not None:
        row["Results"] = [{"Driver": driver, "Constructor": TEAM} for driver in winners]
    return row


def _table(round, kind, identities):
    return [{"round": str(round),
             f"{kind}Standings": [{"position": str(i), "positionText": str(i),
                                   "points": str(points), "wins": "1", kind: who}
                                  for i, (who, points) in enumerate(identities, 1)]}]


def _payload(table, key, rows, *, count=None):
    return {"total": str(count if count is not None else len(rows)), table: {key: rows}}


def _standings(round, kind, rows):
    groups = _table(round, kind, rows) if round else []
    return _payload("StandingsTable", "StandingsLists", groups, count=len(rows))


@pytest.fixture
def jolpica_pages(monkeypatch, tmp_path):
    pages, calls = {}, []
    monkeypatch.setattr(http, "_cache_dir", tmp_path)
    monkeypatch.setattr(http, "_request_state", {})

    def fetch(url):
        parts = urlsplit(url)
        path = parts.path.removeprefix("/ergast/f1/").removesuffix(".json")
        offset = int(parse_qs(parts.query)["offset"][0])
        calls.append((path, offset))
        payload = pages[path, offset]
        if isinstance(payload, OSError):
            raise payload
        return json.dumps({"MRData": payload})

    monkeypatch.setattr(http, "_fetch", fetch)
    return pages, calls


def _clock(monkeypatch, stamp):
    class Clock(datetime):
        @classmethod
        def now(cls, tz):
            return datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)

    monkeypatch.setattr(history, "datetime", Clock)


def _season(pages, *, winners=2, drivers=2, constructors=2):
    dates = ["2026-11-29", "2026-12-06"]
    pages["2026/races", 0] = _payload("RaceTable", "Races", [
        _race(i, day) for i, day in reversed(list(enumerate(dates, 1)))])
    pages["2026/results/1", 0] = _payload("RaceTable", "Races", [
        _race(i, day, [winner]) for i, (day, winner) in enumerate(zip(dates, (FIRST, SECOND)), 1)
        if i <= winners])
    pages["2026/driverStandings", 0] = _standings(
        drivers, "Driver", [(FIRST, 200), (SECOND, 200)] if drivers else [])
    pages["2026/constructorStandings", 0] = _standings(
        constructors, "Constructor", [(TEAM, 390), (RIVAL, 380.5)] if constructors else [])


def test_complete_recap_keeps_source_order_and_points_gaps(jolpica_pages, monkeypatch):
    pages, calls = jolpica_pages
    _clock(monkeypatch, "2026-12-10T00:00:00")
    _season(pages)
    out = f1verse.call_tool("f1_season_recap", {"year": 2026})
    assert out == f1verse.season_recap(2026)
    assert out["status"] == "complete"
    assert len(calls) == 4
    assert out["coverage"]["calendar_rounds"] == out["coverage"]["classified_rounds"] == 2
    assert all(feed["status"] == "available" for feed in out["coverage"]["sources"].values())
    assert [r["round"] for r in out["races"]] == [1, 2]
    assert out["races"][1]["winners"] == [{"driver_id": "second", "driver": "Example TWO",
                                           "constructor_id": "example", "constructor": "Example Racing"}]
    assert out["drivers"]["round"] == out["constructors"]["round"] == 2
    assert [r["id"] for r in out["drivers"]["standings"]] == ["first", "second"]
    assert out["drivers"]["margin_points"] == 0
    assert out["constructors"]["margin_points"] == 9.5
    assert out["constructors"]["standings"][1]["gap_to_leader_points"] == 9.5
    json.dumps(out, allow_nan=False)


@pytest.mark.parametrize("when, winners, drivers, teams, status, finale", [
    ("2026-11-01T00:00:00", 0, 0, 0, "scheduled", "scheduled"),
    ("2026-12-01T00:00:00", 1, 1, 1, "in_progress", "scheduled"),
    ("2026-12-06T00:00:00", 1, 1, 1, "provisional", "awaiting_result"),
    ("2026-12-09T23:59:59", 2, 2, 2, "provisional", "classified"),
    ("2026-12-10T00:00:00", 1, 1, 1, "incomplete", "missing_result"),
    ("2026-12-10T00:00:00", 2, 2, 1, "incomplete", "classified"),
])
def test_recap_distinguishes_calendar_and_data_progress(
        jolpica_pages, monkeypatch, when, winners, drivers, teams, status, finale):
    pages, _ = jolpica_pages
    _clock(monkeypatch, when)
    _season(pages, winners=winners, drivers=drivers, constructors=teams)
    out = f1verse.season_recap(2026)
    assert out["status"] == status
    assert out["races"][1]["status"] == finale
    assert out["coverage"]["missing_result_rounds"] == ([2] if finale == "missing_result" else [])
    assert out["coverage"]["standings_round_mismatches"] == (["constructors"] if drivers != teams else [])


def test_recap_matches_shared_wins_across_pages_and_preserves_unranked_drivers(jolpica_pages):
    pages, calls = jolpica_pages
    dates = ["1951-05-27", "1951-07-01"]
    pages["1951/races", 0] = _payload("RaceTable", "Races", [
        _race(i, day) for i, day in enumerate(dates, 1)])
    for offset, results in ((0, [_race(1, dates[0], [FIRST]), _race(2, dates[1], [FIRST])]),
                            (2, [_race(2, dates[1], [SECOND])])):
        pages["1951/results/1", offset] = _payload("RaceTable", "Races", results, count=3)
    board = _table(2, "Driver", [(FIRST, 16.33), (SECOND, 12.67), (_driver("third", "THR"), 20)])
    standings = board[0]["DriverStandings"]
    del standings[2]["position"]
    standings[2]["positionText"] = "D"
    for offset, rows in ((0, standings[:2]), (2, standings[2:])):
        pages["1951/driverStandings", offset] = _payload(
            "StandingsTable", "StandingsLists", [{"round": "2", "DriverStandings": rows}], count=3)
    out = f1verse.season_recap(1951)
    assert out["status"] == "complete"
    assert [w["driver_id"] for w in out["races"][1]["winners"]] == ["first", "second"]
    assert out["drivers"]["margin_points"] == 3.66
    assert out["drivers"]["standings"][2]["position_text"] == "D"
    assert out["drivers"]["standings"][2]["gap_to_leader_points"] is None
    assert out["constructors"] == {"round": None, "standings": [], "margin_points": None}
    assert out["coverage"]["sources"]["constructors"]["status"] == "not_applicable"
    assert calls == [("1951/races", 0), ("1951/results/1", 0), ("1951/results/1", 2),
                     ("1951/driverStandings", 0), ("1951/driverStandings", 2)]


def test_mismatched_calendar_identity_cannot_attach_a_winner(jolpica_pages, monkeypatch):
    pages, _ = jolpica_pages
    _clock(monkeypatch, "2026-12-20T00:00:00")
    _season(pages)
    pages["2026/results/1", 0]["RaceTable"]["Races"][1]["Circuit"]["circuitId"] = "different"
    out = f1verse.season_recap(2026)
    assert out["status"] == "incomplete"
    assert out["races"][1]["winners"] == []
    assert out["coverage"]["unmatched_result_rounds"] == [2]


def test_missing_calendar_cannot_certify_standings(jolpica_pages):
    pages, _ = jolpica_pages
    _season(pages)
    pages["2026/races", 0] = _payload("RaceTable", "Races", [])
    out = f1verse.season_recap(2026)
    assert out["status"] == "unavailable"
    assert out["coverage"]["calendar_rounds_contiguous"] is None
    assert out["drivers"]["round"] == out["constructors"]["round"] == 2


def test_truncated_results_cannot_certify_all_rounds(jolpica_pages, monkeypatch):
    pages, _ = jolpica_pages
    _clock(monkeypatch, "2026-12-20T00:00:00")
    _season(pages)
    pages["2026/results/1", 0]["total"] = "3"
    pages["2026/results/1", 2] = _payload("RaceTable", "Races", [], count=3)
    out = f1verse.season_recap(2026)
    assert out["status"] == "incomplete"
    assert out["coverage"]["classified_rounds"] == 2
    assert out["coverage"]["sources"]["results"]["status"] == "partial"


@pytest.mark.parametrize("change", ["shared_lead", "negative_margin", "empty", "non_finite"])
def test_inconsistent_standings_block_completion_and_gaps(jolpica_pages, monkeypatch, change):
    pages, _ = jolpica_pages
    _clock(monkeypatch, "2026-12-20T00:00:00")
    _season(pages)
    payload = pages["2026/driverStandings", 0]
    rows = payload["StandingsTable"]["StandingsLists"][0]["DriverStandings"]
    if change == "shared_lead":
        rows[1]["position"] = "1"
    elif change == "negative_margin":
        rows[1]["points"] = "201"
    elif change == "empty":
        rows.clear()
        payload["total"] = "0"
    else:
        rows[1]["points"] = "NaN"
    out = f1verse.season_recap(2026)
    assert out["status"] == "incomplete"
    assert out["coverage"]["sources"]["drivers"]["status"] == "invalid_response"
    assert out["drivers"]["margin_points"] is None
    assert all(r["gap_to_leader_points"] is None for r in out["drivers"]["standings"])
    if change == "non_finite":
        assert out["drivers"]["standings"][1]["points"] is None
    json.dumps(out, allow_nan=False)


def test_stale_and_unavailable_sources_are_visible(jolpica_pages, monkeypatch):
    pages, _ = jolpica_pages
    _clock(monkeypatch, "2026-12-20T00:00:00")
    _season(pages)
    path = "2026/driverStandings"
    pages[path, 0] = OSError("upstream unavailable")
    first = f1verse.season_recap(2026)
    assert first["status"] == "incomplete"
    assert first["coverage"]["sources"]["drivers"]["status"] == "unavailable"
    assert first["drivers"]["standings"] == []

    _season(pages)
    complete = f1verse.season_recap(2026)
    assert complete["status"] == "complete"
    url = complete["coverage"]["sources"]["drivers"]["pages"][0]["url"]
    os.utime(http._entry(url), (0, 0))
    pages[path, 0] = OSError("upstream unavailable")
    stale = f1verse.season_recap(2026)
    assert stale["status"] == "incomplete"
    assert stale["drivers"] == complete["drivers"]
    assert stale["coverage"]["sources"]["drivers"]["status"] == "stale"


def test_season_shape_retains_countback_and_missing_rounds(jolpica_pages, monkeypatch):
    pages, _ = jolpica_pages
    _clock(monkeypatch, "2026-12-20T00:00:00")
    _season(pages)
    # Drivers finish tied. P2 led round one, and P1 had no published row yet.
    pages["2026/1/driverStandings", 0] = _standings(1, "Driver", [(SECOND, 20)])
    out = f1verse.call_tool("f1_season_shape", {"year": 2026})
    assert out["final_margin"] == 0
    assert out["leader_by_round"] == ["TWO", "ONE"]
    assert out["lead_changes"] == [{"round": 2, "from": "TWO", "to": "ONE"}]
    assert out["contenders"][0]["points"] == [None, 200]
    assert out["coverage"]["missing_rounds"] == []


def test_season_shape_does_not_bridge_a_failed_checkpoint(jolpica_pages, monkeypatch):
    pages, _ = jolpica_pages
    _clock(monkeypatch, "2026-12-20T00:00:00")
    _season(pages)
    pages["2026/1/driverStandings", 0] = OSError("unavailable")
    out = f1verse.season_shape(2026)
    assert out["coverage"]["missing_rounds"] == [1]
    assert out["leader_by_round"] == [None, "ONE"]
    assert out["lead_changes"] == []
    assert out["rounds"] == 2


def test_season_shape_with_races_left_has_no_final_margin(jolpica_pages, monkeypatch):
    pages, _ = jolpica_pages
    _clock(monkeypatch, "2026-12-01T00:00:00")
    _season(pages, winners=1, drivers=1, constructors=1)
    out = f1verse.season_shape(2026)
    assert out["final_margin"] is None
    assert out["coverage"]["season_status"] == "in_progress"
