# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

"""Championship projection mechanics, without touching the network."""
import pytest

from f1verse import http, predict
from f1verse.predict import (RACE_POINTS, SPRINT_POINTS, _order_from_draws,
                             championship_projection, title_scenarios)


class _Rng:
    """Deterministic stand-in: random() walks a fixed cycle."""

    def __init__(self, vals):
        self.vals, self.i = vals, 0

    def random(self):
        v = self.vals[self.i % len(self.vals)]
        self.i += 1
        return v


def test_points_tables_match_the_regulations():
    assert RACE_POINTS[1] == 25 and RACE_POINTS[10] == 1
    assert sum(RACE_POINTS.values()) == 101        # a full race, all scorers
    assert SPRINT_POINTS[1] == 8 and SPRINT_POINTS[8] == 1
    assert 11 not in RACE_POINTS and 9 not in SPRINT_POINTS


def test_draws_become_one_valid_finishing_order():
    order = _order_from_draws({"A": 1, "B": 2, "C": 3}, _Rng([0.1, 0.2, 0.3]))
    assert order == ["A", "B", "C"]
    # every driver appears exactly once — no simulated race has two winners
    assert sorted(order) == ["A", "B", "C"]


def test_equal_draws_are_broken_without_dropping_anyone():
    order = _order_from_draws({"A": 4, "B": 4, "C": 4}, _Rng([0.9, 0.1, 0.5]))
    assert sorted(order) == ["A", "B", "C"]
    assert order[0] == "B"            # smallest jitter wins the tie


def test_a_finished_season_reports_the_champion_not_a_probability(monkeypatch):
    monkeypatch.setattr(predict, "_standings_at",
                        lambda y, a: ([{"position": 1, "name": "VER",
                                        "points": 400.0, "wins": 10},
                                       {"position": 2, "name": "NOR",
                                        "points": 400.0, "wins": 10}], 24))
    monkeypatch.setattr(predict.jolpica, "get", lambda path, ttl: {
        "RaceTable": {"Races": [{"round": str(n)} for n in range(1, 25)]},
    })
    out = championship_projection(2023)
    assert out["settled"] is True and out["champion"] == "VER"
    assert "drivers" not in out

    scenarios = title_scenarios(2023)
    assert scenarios["rounds_left"] == 0
    assert scenarios["still_alive"] == 1
    assert [d["still_possible"] for d in scenarios["drivers"]] == [True, False]


def test_remaining_rounds_refreshes_on_the_schedule_cadence(monkeypatch):
    def get_calendar(path, ttl):
        assert path == "2026"
        assert ttl == http.TTL_SCHEDULE
        return {"RaceTable": {"Races": [
            *({"round": str(n)} for n in range(1, 13)),
            {"round": "13", "raceName": "Next Grand Prix", "Sprint": {}},
        ]}}

    monkeypatch.setattr(predict.jolpica, "get", get_calendar)
    assert predict.remaining_rounds(2026, 12) == [
        {"round": 13, "name": "Next Grand Prix", "sprint": True},
    ]


@pytest.mark.parametrize("calendar", [
    {"RaceTable": {"Races": []}, "total": "0"},
    {"RaceTable": {"Races": [{}]}},
    {"RaceTable": {"Races": [{"round": "24"}] * 24}},
    {"RaceTable": {"Races": [{"round": str(n)} for n in range(2, 26)]}},
    {"RaceTable": {"Races": [{"round": "24"}]}, "total": "25"},
    {"RaceTable": {"Races": [{"round": "23"}]}},
])
def test_unavailable_calendar_cannot_crown_the_standings_leader(monkeypatch, calendar):
    rows = [{"position": 1, "name": "VER", "points": 400.0, "wins": 15}]
    monkeypatch.setattr(predict, "_standings_at", lambda y, a: (rows, 24))
    monkeypatch.setattr(predict.jolpica, "get", lambda path, ttl: calendar)

    projection = championship_projection(2026)
    assert projection["settled"] is False
    assert projection["champion"] is None
    assert projection["complete"] is False
    assert "calendar" in projection["reason"]

    scenarios = title_scenarios(2026)
    assert scenarios["complete"] is False
    assert scenarios["rounds_left"] is None
    assert scenarios["max_points_available"] is None
    assert scenarios["still_alive"] is None
    assert "calendar" in scenarios["reason"]


@pytest.mark.parametrize("as_of", [None, 24])
def test_absent_standings_are_reported_as_incomplete(monkeypatch, as_of):
    def get_standings(path):
        assert path == ("2026/driverStandings" if as_of is None
                        else "2026/24/driverStandings")
        return {"StandingsTable": {"StandingsLists": []}}

    monkeypatch.setattr(predict.jolpica, "get", get_standings)
    projection = championship_projection(2026, as_of=as_of)
    assert projection["settled"] is False
    assert projection["champion"] is None
    assert projection["complete"] is False
    assert "standings" in projection["reason"]

    scenarios = title_scenarios(2026, as_of=as_of)
    assert scenarios["complete"] is False
    assert scenarios["after_round"] == as_of
    assert scenarios["leader"] is None
    assert scenarios["still_alive"] is None
    assert "standings" in scenarios["reason"]


def test_maximum_points_tie_remains_possible_before_the_final_round(monkeypatch):
    rows = [{"position": 1, "name": "AAA", "points": 100.0},
            {"position": 2, "name": "BBB", "points": 75.0}]
    _stub(monkeypatch, rows, [{"round": 13, "sprint": False}], {})
    assert title_scenarios(2026)["still_alive"] == 2


def _stub(monkeypatch, rows, rounds, form):
    import f1verse.predict as P
    monkeypatch.setattr(P, "_standings_at", lambda y, a: (rows, 12))
    monkeypatch.setattr(P, "remaining_rounds", lambda y, r: rounds)
    monkeypatch.setattr(P, "_season_form", lambda y, r: form)


def test_a_runaway_leader_is_near_certain_and_the_run_is_reproducible(monkeypatch):
    rows = [{"position": 1, "name": "AAA", "points": 300.0, "wins": 10},
            {"position": 2, "name": "BBB", "points": 100.0, "wins": 0}]
    form = {"AAA": {"finishes": [1, 1, 1, 2], "started": 4, "retired": 0,
                    "dnf_rate": 0.0},
            "BBB": {"finishes": [3, 4, 5, 6], "started": 4, "retired": 0,
                    "dnf_rate": 0.0}}
    _stub(monkeypatch, rows, [{"round": 13, "name": "X", "sprint": False}], form)
    a = championship_projection(2026, runs=300, seed=5)
    b = championship_projection(2026, runs=300, seed=5)
    assert a == b                                   # same seed, same numbers
    lead = next(d for d in a["drivers"] if d["driver"] == "AAA")
    assert lead["title_probability"] > 0.99
    assert abs(sum(d["title_probability"] for d in a["drivers"]) - 1.0) < 1e-9


def test_probabilities_carry_their_evidence(monkeypatch):
    rows = [{"position": 1, "name": "AAA", "points": 200.0, "wins": 5},
            {"position": 2, "name": "BBB", "points": 190.0, "wins": 4}]
    form = {"AAA": {"finishes": [1, 2, 3, 4, 5], "started": 6, "retired": 1,
                    "dnf_rate": 0.167},
            "BBB": {"finishes": [1, 2, 3, 4, 5], "started": 5, "retired": 0,
                    "dnf_rate": 0.0}}
    _stub(monkeypatch, rows, [{"round": 13, "name": "X", "sprint": True}], form)
    out = championship_projection(2026, runs=200, seed=3)
    row = out["drivers"][0]
    for field in ("races_in_sample", "measured_dnf_rate",
                  "projected_points_p10", "projected_points_p90"):
        assert field in row
    assert out["assumptions"]["seed"] == 3
    assert out["sprints_left"] == 1
    # the ignored factors are stated, not implied
    assert "car development" in out["assumptions"]["ignores"]


def test_a_driver_with_too_few_races_is_named_rather_than_zeroed(monkeypatch):
    rows = [{"position": 1, "name": "AAA", "points": 200.0, "wins": 5},
            {"position": 2, "name": "NEW", "points": 4.0, "wins": 0}]
    form = {"AAA": {"finishes": [1, 1, 2, 3], "started": 4, "retired": 0,
                    "dnf_rate": 0.0},
            "NEW": {"finishes": [12], "started": 1, "retired": 0,
                    "dnf_rate": 0.0}}
    _stub(monkeypatch, rows, [{"round": 13, "name": "X", "sprint": False}], form)
    out = championship_projection(2026, runs=100, seed=1, min_races=3)
    assert out["not_modelled"] == ["NEW"]
    assert all(d["driver"] != "NEW" for d in out["drivers"])


@pytest.mark.parametrize("status", ["complete", "provisional", "in_progress", "incomplete"])
def test_current_year_uses_completed_results_only(monkeypatch, status):
    from datetime import datetime, timezone
    from f1verse import history

    year = datetime.now(timezone.utc).year
    board = {"round": 23, "standings": [
        {"name": "AAA", "points": 300}, {"name": "BBB", "points": 299}]}
    monkeypatch.setattr(history, "season_recap", lambda y: {"status": status, "drivers": board})
    monkeypatch.setattr(predict, "championship_projection", lambda *a, **kw: {"drivers": [
        {"driver": "AAA", "title_probability": 0.6, "projected_points_p10": 270,
         "projected_points_p90": 330},
        {"driver": "BBB", "title_probability": 0.4, "projected_points_p10": 270,
         "projected_points_p90": 330}]})

    margins = history.title_margins(first=year, last=year)
    report = predict.backtest_projection(first=year, last=year, checkpoints=[12])
    if status == "complete":
        assert margins[0]["margin"] == 1
        assert report["forecasts_tested"] == 1
        assert report["cases"][0]["actual"] == "AAA"
    else:
        assert margins == []
        assert report["forecasts_tested"] == 0
        assert report["excluded"] == [{"year": year, "reason": "final standings unavailable"}]


def test_title_tool_replays_one_checkpoint_for_both_answers(monkeypatch):
    import f1verse
    seen = []

    def checkpoint(year, as_of):
        seen.append((year, as_of))
        return [{"name": "AAA", "points": 20, "wins": 0}], as_of

    monkeypatch.setattr(predict, "_standings_at", checkpoint)
    monkeypatch.setattr(predict, "remaining_rounds", lambda year, done: [])
    out = f1verse.call_tool("f1_title_race", {"year": 2026, "as_of": 12})
    assert seen == [(2026, 12), (2026, 12)]
    assert out["projection"]["after_round"] == out["scenarios"]["after_round"] == 12
    with pytest.raises(ValueError, match="as_of"):
        f1verse.call_tool("f1_title_race", {"year": 2026, "as_of": 0})


def test_wrong_checkpoint_is_not_returned_as_a_replay(monkeypatch):
    monkeypatch.setattr(predict, "_standings_at", lambda *a: ([{"name": "AAA"}], 23))
    out = championship_projection(2026, as_of=12)
    assert not out["complete"] and out["champion"] is None
    assert "requested round 12" in out["reason"]
