# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

"""Historic pagination stops safely and can stream rows."""
import pytest

from f1verse.sources import jolpica


def test_iter_paged_uses_actual_rows_for_next_offset(monkeypatch):
    offsets = []
    def fake_get(path, limit, offset, ttl):
        offsets.append(offset)
        rows = ([{"id": 1}, {"id": 2}] if offset == 0
                else [{"id": 3}])
        return {"total": "3", "Table": {"Rows": rows}}

    monkeypatch.setattr(jolpica, "get", fake_get)
    rows = list(jolpica.iter_paged("x", "Table", "Rows", page=100))
    assert rows == [{"id": 1}, {"id": 2}, {"id": 3}]
    assert offsets == [0, 2]


def test_iter_paged_has_hard_page_limit(monkeypatch):
    monkeypatch.setattr(jolpica, "get", lambda *args, **kwargs:
                        {"total": "999", "Table": {"Rows": [{"id": 1}]}})
    with pytest.raises(RuntimeError, match="exceeded 2 pages"):
        list(jolpica.iter_paged("x", "Table", "Rows", max_pages=2))


def test_career_and_form_agree_on_lapped_finishes_and_non_starters(monkeypatch):
    from f1verse import career, predict

    samples = [("Finished", "2"), ("+1 Lap", "5"), ("+2 Laps", "7"),
               ("Lapped", "8"), ("Lapped", "R"), ("Retired", "R"),
               ("Retired", "11"), ("Did not start", "W")]
    races = [{"season": "2026", "Results": [{
        "Driver": {"code": "ONE", "driverId": "example"},
        "Constructor": {"name": "Example"}, "status": status,
        "position": rank if rank.isdigit() else "20", "positionText": rank,
    }]} for status, rank in samples]

    def paged(path, table, key, ttl):
        assert ttl == jolpica.http.TTL_STANDINGS
        return races

    def one_round(path):
        return {"RaceTable": {"Races": [races[int(path.split("/")[1]) - 1]]}}

    monkeypatch.setattr(jolpica, "paged", paged)
    monkeypatch.setattr(jolpica, "get", one_round)
    summary = career("example")
    form = predict._season_form(2026, len(races))["ONE"]
    assert summary["starts"] == form["started"] == 7
    assert summary["dnfs"] == form["retired"] == 3
    assert form["finishes"] == [2, 5, 7, 8]
