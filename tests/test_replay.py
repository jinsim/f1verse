# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim

"""Check offline export, lap evidence and the CLI with a small fake race."""
import json
import re

import pytest

import f1verse
from f1verse import __main__ as cli
from f1verse._replay import _race_data


class Example:
    KIND = "Race"
    _order = f1verse.Race._order
    laps = [
        {"driver_number": n, "lap_number": lap, "date_start": stamp}
        for n, lap, stamp in [
            (1, 1, "a"), (2, 1, "a"), (3, 1, "b"),
            (2, 2, "c"), (1, 2, "d"), (3, 2, None),
            (1, 10, "g"), (2, 10, "e"), (1, 10, "f"),
        ]
    ]

    def abbr(self, number):
        return ("FOX", "RAY", "JET")[number - 1]

    def quality_report(self):
        return {"generated_at": "now", "warnings": ["missing timing"],
                "publishable": False, "state": "provisional"}

    def story(self):
        return {
            "event": {"year": 2026, "name": "</script><script>failure()</script>",
                      "session": "Sprint", "total_laps": 10},
            "timeline": [{"lap": 2, "title": "Lead change"},
                         {"lap": 3, "title": "Unknown", "kind_of_claim": "conflicting"}],
            "interruptions": {"sc_vsc_bands": [[3, 4]], "red_flag_laps": [5]},
            "sources": ["fixture"], "results": [{"abbr": "FOX", "position": 1}],
            "stints": {},
        }


def test_starts_are_not_classifications():
    data = _race_data(Example())
    assert data["initial"] == 2
    assert data["order"] == {"1": [None, None, "JET"], "2": ["RAY", "FOX"],
                             "10": ["RAY", None, None]}
    assert data["results"][0]["abbr"] == "FOX"
    assert data["events"] == [{"lap": 2, "title": "Lead change"}]
    assert data["cautions"] == [[3, 4]] and data["reds"] == [5]
    assert not data["publishable"] and data["warnings"] == ["missing timing"]


def test_html_embeds_only_inert_source_values():
    page = f1verse.replay_html(Example())
    assert "<script>failure()" not in page
    assert page.count("</script>") == 2
    assert "<script src" not in page and "<link " not in page
    payload = re.search(r'id="fv-data">(.*?)</script>', page).group(1)
    assert json.loads(payload) == _race_data(Example())
    assert json.loads(json.dumps(page)) == page


def test_unavailable_order():
    race = Example()
    race.laps = race.laps[:2]
    with pytest.raises(ValueError, match="distinct lap starts"):
        f1verse.replay_html(race)
    with pytest.raises(TypeError, match="modern Race"):
        f1verse.replay_html(object())


def test_demo_is_offline_and_non_destructive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "load", lambda *args: pytest.fail("unexpected fetch"))
    cli.main(["demo"])
    path = tmp_path / "demo.html"
    assert "Fictional demo" in path.read_text()
    path.write_text("keep me")
    for args in (["demo"], ["replay", "2026", "12", "-o", str(path)],
                 ["demo", "-o", "example.txt"], ["replay", "2020", "1"],
                 ["replay", "2026", "0"]):
        with pytest.raises(SystemExit) as exc:
            cli.main(args)
        assert exc.value.code == 2
    assert path.read_text() == "keep me"


def test_replay_cli(tmp_path, monkeypatch):
    def load(year, rnd):
        assert (year, rnd) == (2026, 12)
        return Example()

    monkeypatch.setattr(cli, "load", load)
    target = tmp_path / "example.html"
    cli.main(["replay", "2026", "12", "-o", str(target)])
    assert target.read_text() == f1verse.replay_html(Example())


def test_reference_race_replay(race):
    data = _race_data(race)
    assert data["laps"] == 72
    assert data["results"][0]["abbr"] == "NOR"
    assert data["order"]["2"][0] == "NOR"
    assert data["reds"] and len(data["cautions"]) == 2
    assert data["demo"] is False
