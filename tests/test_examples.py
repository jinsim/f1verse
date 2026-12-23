# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

import runpy
from pathlib import Path

import pytest

import f1verse

_SCRIPT = Path(__file__).resolve().parents[1] / "examples" / "compare_drivers.py"
compare_drivers = runpy.run_path(str(_SCRIPT))
comparison = compare_drivers["comparison"]


@pytest.fixture
def recap():
    return {
        "year": 2026,
        "status": "incomplete",
        "drivers": {"round": 1, "standings": [
            {"id": "lane", "full_name": "Alex Lane", "abbr": "LAN",
             "position": 1, "position_text": "1", "points": 12.67},
            {"id": "lake", "full_name": "Bryn Lake", "abbr": "LAK",
             "position": 2, "position_text": "2", "points": 12.67},
        ]},
        "races": [
            {"round": 1, "race": "Example Grand Prix", "status": "classified", "winners": [
                {"driver_id": "lane", "driver": "Alex Lane"},
                {"driver_id": "lake", "driver": "Bryn Lake"},
            ]},
            {"round": 2, "race": "Unreported Grand Prix", "status": "missing_result", "winners": []},
        ],
        "coverage": {
            "source": "jolpica",
            "calendar_rounds": 2,
            "classified_rounds": 1,
            "sources": {"calendar": {"status": "available"}, "results": {"status": "partial"},
                        "drivers": {"status": "available"}},
            "missing_result_rounds": [2],
            "unmatched_result_rounds": [],
            "standings_round_mismatches": [],
        },
    }


def test_driver_comparison_cli_keeps_coverage_rank_and_shared_wins(recap, monkeypatch, capsys):
    def season_recap(year):
        assert year == recap["year"]
        return recap

    monkeypatch.setattr(f1verse, "season_recap", season_recap)
    compare_drivers["main"](["2026", "LAN", "bryn lake"])

    output = capsys.readouterr().out
    assert "2026 season — incomplete" in output
    assert "1/2 classified" in output
    assert "Driver standings round: 1" in output
    assert "results partial" in output
    assert "Missing results: 2" in output
    assert "Championship position: 1" in output
    assert "Championship position: 2" in output
    assert output.count("Example Grand Prix (shared win)") == 2
    assert "0 (tied on points)" in output


def test_driver_comparison_keeps_missing_standings_and_known_wins(recap):
    recap["drivers"]["standings"].pop()
    output = comparison(recap, "lane", "Bryn Lake")
    assert "Championship position: unavailable" in output
    assert "Championship points: unavailable" in output
    assert "Championship points margin: unavailable" in output
    assert output.count("Grand Prix wins in covered rounds: 1") == 2


def test_driver_comparison_distinguishes_zero_and_unavailable_wins(recap):
    recap["races"][0]["winners"].pop()
    assert "Grand Prix wins in covered rounds: 0" in comparison(recap, "lane", "lake")
    recap["races"] = []
    recap["coverage"]["classified_rounds"] = 0
    output = comparison(recap, "lane", "lake")
    assert output.count("Grand Prix wins: unavailable") == 2


def test_driver_comparison_reports_exact_margin_for_unranked_driver(recap):
    recap["drivers"]["standings"][1].update(points=16.33, position=None, position_text="D")
    output = comparison(recap, "lane", "lake")
    assert "Championship position: D" in output
    assert "Championship points margin: 3.66 points to Bryn Lake" in output


def test_driver_comparison_requests_ids_for_ambiguous_abbreviations(recap):
    recap["drivers"]["standings"][1]["abbr"] = "LAN"
    with pytest.raises(ValueError, match=r"matches several drivers.*lake, lane"):
        comparison(recap, "LAN", "lake")
    assert "Alex Lane (lane)" in comparison(recap, "lane", "lake")
    with pytest.raises(ValueError, match="Both selections refer to lane"):
        comparison(recap, "lane", "Alex Lane")
