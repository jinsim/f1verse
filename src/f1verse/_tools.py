# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

"""Agent-facing tool catalogue — the library describes itself.

An LLM pipeline should not need a hand-written adapter to call f1verse.
:func:`catalog` emits ready-to-use tool definitions and :func:`call`
executes one by name, so wiring f1verse into an agent is three lines:

>>> import f1verse
>>> f1verse.tools()                       # JSON schemas, MCP dialect
>>> f1verse.call_tool("f1_race_story", {"year": 2026, "round": 12})

Both are plain stdlib and JSON-safe, like everything else here. The same
catalogue backs the bundled MCP server (``f1verse-mcp``).
"""
from __future__ import annotations

import math

from ._json import jsonsafe

_YEAR = {"type": "integer", "minimum": 1950,
         "description": "Season year, e.g. 2026. Race data 2023+."}
_ROUND = {"type": "integer", "minimum": 1,
          "description": "Round number within the season, 1-based."}
_SESSION = {"type": "string",
            "description": "Session name as the calendar spells it: Race, "
                           "Qualifying, Sprint, Sprint Qualifying, Practice 1-3. "
                           "Defaults to Race.",
            "default": "Race"}
_CIRCUIT_ID = {"type": "string",
               "description": "Stable circuit id from f1_circuit_directory, "
                              "e.g. 'monza', 'spa' or 'nurburgring'."}

_SPECS = [
    {
        "name": "f1_source_status",
        "summary": "Last observed access state for each data source.",
        "description": "No network probe. Distinguishes authentication, rate limits, "
                       "availability and sources not yet checked in this process.",
        "params": {}, "required": [],
    },
    {
        "name": "f1_race_events",
        "summary": "Evidence-linked race and pit-cycle events.",
        "description": "Stable event IDs, input lineage and observed gap changes. "
                       "No causal strategy claim or media download.",
        "params": {"year": _YEAR, "round": _ROUND}, "required": ["year", "round"],
    },
    {
        "name": "f1_turning_points",
        "summary": "Ranked retrospective race turning-point candidates.",
        "description": "Ranks observed events by an explicit fixed event-kind heuristic. "
                       "Uses future race information; not a live forecast or win-value model.",
        "params": {"year": _YEAR, "round": _ROUND,
                   "limit": {"type": "integer", "minimum": 1, "maximum": 100,
                             "default": 10, "description": "Maximum candidate events."}},
        "required": ["year", "round"],
    },
    {
        "name": "f1_pace_changes",
        "summary": "Persistent retrospective pace shifts within clean stints.",
        "description": "Adjacent clean-lap windows, with trend removed, detect pace changes. "
                       "Excluded laps are boundaries; the method does not identify a cause.",
        "params": {"year": _YEAR, "round": _ROUND}, "required": ["year", "round"],
    },
    {
        "name": "f1_retirement_risk",
        "summary": "Observed retirement survival across selected settled races.",
        "description": "All-cause Kaplan-Meier over completed laps. Finishes are censored. "
                       "Not a calibrated future reliability forecast; causes are unavailable.",
        "params": {"year": _YEAR,
                   "rounds": {"type": "array", "items": {"type": "integer", "minimum": 1},
                              "minItems": 1, "maxItems": 10,
                              "description": "Up to ten rounds to pool; repeated rounds deduplicated."}},
        "required": ["year", "rounds"],
    },
    {
        "name": "f1_race_story",
        "summary": "Everything that happened in one race, as structured JSON.",
        "description": (
            "The whole race in one call: final results with broadcast-convention "
            "gaps, lead changes, laps led per driver, the event timeline, tyre "
            "stints, median race pace (pit/SC/VSC laps excluded), and safety-car "
            "interruptions. Use this first for any 'what happened in race X' "
            "question — it is one request instead of six."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_race_brief",
        "summary": "A short factual race summary in plain English.",
        "description": (
            "A publishable prose summary of a race, built from templates only — "
            "every number in it comes from the data, so it is safe to quote "
            "verbatim. Use when the user wants a readable recap rather than "
            "fields to compute with."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_session_results",
        "summary": "Classification for any session of a weekend.",
        "description": (
            "Results for one session, classified the way that kind of session "
            "actually is: races give position and gap (lapped cars as '+1 LAP'), "
            "qualifying gives per-segment times with gaps to that segment's "
            "fastest and where each driver was eliminated, practice gives a "
            "best-lap table."),
        "params": {"year": _YEAR, "round": _ROUND, "session": _SESSION},
        "required": ["year", "round"],
    },
    {
        "name": "f1_weekend_sessions",
        "summary": "Which sessions a given round has, in order.",
        "description": (
            "Lists the sessions of a race weekend with start and end times — the "
            "valid inputs for the 'session' argument of the other tools. Call "
            "this when unsure whether a round was a sprint weekend."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_season_status",
        "summary": "Where the season stands right now and what is next.",
        "description": (
            "The latest completed race, sessions that have finished and settled, "
            "the next session and how many hours until it starts. Use this to "
            "answer 'when is the next race' or to resolve 'the last race' into a "
            "concrete round number before calling the other tools."),
        "params": {"year": _YEAR},
        "required": ["year"],
    },
    {
        "name": "f1_standings",
        "summary": "Championship standings after the latest completed round.",
        "description": (
            "Drivers' or constructors' championship table, with points and wins, "
            "as of the most recent round that has been scored."),
        "params": {"year": _YEAR,
                   "kind": {"type": "string", "enum": ["driver", "constructor"],
                            "default": "driver",
                            "description": "Which championship table to return."}},
        "required": ["year"],
    },
    {
        "name": "f1_season_recap",
        "summary": "Grand Prix winners and championship standings for one season.",
        "description": (
            "Jolpica's calendar, race winners, both championship tables, points gaps "
            "and coverage from 1950 onward. The constructors' championship starts in "
            "1958. Each table names its source round. Interpret the standings as a "
            "season-end classification when status is complete."),
        "params": {"year": {"type": "integer", "minimum": 1950, "maximum": 9999,
                            "description": "Championship season year, e.g. 2026."}},
        "required": ["year"],
    },
    {
        "name": "f1_driver_career",
        "summary": "A driver's career totals, 1950 to today.",
        "description": (
            "Starts, wins, podiums, poles and points for one driver across all "
            "of F1 history, plus the next round-number milestones they are "
            "approaching. Takes an Ergast-style driver id such as "
            "'max_verstappen', 'hamilton' or 'leclerc'."),
        "params": {"driver_id": {"type": "string",
                                 "description": "Ergast/Jolpica driver id, e.g. "
                                                "'max_verstappen', 'hamilton'."}},
        "required": ["driver_id"],
    },
    {
        "name": "f1_data_quality",
        "summary": "Is this session's data complete, current and safe to publish?",
        "description": (
            "Completeness per field, how old the fetched copy is, whether the "
            "classification is still provisional (stewards rewrite results hours "
            "after the flag), corrections observed so far, agreement between "
            "independent sources, and a single 'publishable' verdict. Call this "
            "before stating a result as final, especially within a few hours of "
            "a session ending."),
        "params": {"year": _YEAR, "round": _ROUND, "session": _SESSION},
        "required": ["year", "round"],
    },
    {
        "name": "f1_tyre_wear",
        "summary": "How fast each set of tyres degraded, stint by stint.",
        "description": (
            "Raw clean-stint lap-time trends and fuel-scenario corrected "
            "degradation, with exclusions, sample sizes and sensitivity. "
            "2026+ corrected wear requires an explicit fuel_model; without it "
            "only raw trends are available. Earlier default coefficients are "
            "illustrative assumptions, not measured fuel. Circuit abrasion is "
            "a scenario index, not a measured surface property."),
        "params": {"year": _YEAR, "round": _ROUND,
                   "fuel_model": {
                       "type": "object",
                       "description": "Optional caller fuel scenario, not measured fuel. Required for 2026+ corrected wear.",
                       "properties": {
                           "start_kg": {"type": "number", "minimum": 0,
                                        "description": "Assumed starting fuel mass, kg."},
                           "burn_kg_per_lap": {"type": "number", "minimum": 0,
                                               "description": "Assumed fuel burned per lap, kg."},
                           "cost_s_per_kg": {"type": "number", "minimum": 0,
                                             "description": "Assumed lap-time cost per kg, seconds."}},
                       "required": ["start_kg", "burn_kg_per_lap", "cost_s_per_kg"],
                       "additionalProperties": False}},
        "required": ["year", "round"],
    },
    {
        "name": "f1_deleted_laps",
        "summary": "Lap times the stewards struck out, with reinstatements.",
        "description": (
            "Every lap-time deletion race control announced in a session, with "
            "the car, the time, the stated reason, and whether the deletion "
            "still stands — a reinstated lap is reported with the reversal "
            "visible rather than silently dropped. Use before treating a "
            "fastest lap or a qualifying position as settled."),
        "params": {"year": _YEAR, "round": _ROUND, "session": _SESSION},
        "required": ["year", "round"],
    },
    {
        "name": "f1_running_order",
        "summary": "Who was where at the end of every lap.",
        "description": (
            "The order on track lap by lap, plus how much each lap churned "
            "and who made the biggest single gain. This is the data behind "
            "any position-change chart; use it for 'how did the race "
            "unfold' rather than fetching results and guessing."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_battles",
        "summary": "Pairs that ran nose-to-tail, and for how long.",
        "description": (
            "Every stretch where two cars held consecutive positions within "
            "1.5 seconds for at least three laps, with the closest the gap "
            "got. Finds the fights a results table hides — a scrap for "
            "eighth that ran twenty laps never shows up in the standings."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_archive_race",
        "summary": "A race from 1996-2022, before the live-timing feeds.",
        "description": (
            "Results, lap-by-lap running order, lead changes and laps led "
            "for the seasons the modern feeds do not cover. Pit stops are "
            "included from 2011. The reply carries a 'coverage' block "
            "naming exactly what that era does and does not hold, so an "
            "absent field is never mistaken for a zero. Use f1_race_story "
            "for 2023 onward — it knows strictly more."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_closest_titles",
        "summary": "Championships ranked by how close they finished.",
        "description": (
            "The smallest title margins in history, measured both in points "
            "and relative to what a win was worth that season. Current-year "
            "standings enter this ranking only after a complete recap."),
        "params": {"top": {"type": "integer",
                           "description": "How many seasons to return."}},
        "required": [],
    },
    {
        "name": "f1_season_shape",
        "summary": "How a championship unfolded, round by round.",
        "description": (
            "Each contender's running points total, who led after every "
            "round and where the lead changed hands. Inspect missing_rounds "
            "in coverage before comparing checkpoints. The final margin "
            "is only available for a completed season."),
        "params": {"year": _YEAR},
        "required": ["year"],
    },
    {
        "name": "f1_highlights",
        "summary": "The stretches of a race worth watching.",
        "description": (
            "Windows where the timing feed's own passing signals cluster, "
            "ranked by density. An editing index rather than a verdict — "
            "it says where cars were changing state, not that a pass "
            "completed. 2023 onward."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_title_race",
        "summary": "Championship win probability, and who is still mathematically alive.",
        "description": (
            "Two answers to 'who wins the title', kept deliberately apart. "
            "First the arithmetic: maximum points still available, and who "
            "is therefore out for certain — a fact, not a forecast. Then the "
            "projection: the rest of the season simulated thousands of "
            "times, resampling each driver from the positions they have "
            "actually finished in, with retirements at their measured rate. "
            "Every run first re-draws the driver's own level, so a short "
            "season widens the answer rather than hiding inside it. Returns "
            "the assumptions and sample sizes it stands on; the same seed "
            "returns the same numbers. Use as_of to replay a prior round with "
            "current corrected data. A settled projection gives the champion."),
        "params": {"year": _YEAR,
                   "as_of": {"type": "integer", "minimum": 1,
                             "description": "Replay the standings after this round. "
                                            "Omit for the latest standings."},
                   "runs": {"type": "integer", "default": 20000,
                            "description": "Simulated seasons. More is "
                                           "steadier and slower."}},
        "required": ["year"],
    },
    {
        "name": "f1_circuit_profile",
        "summary": "A circuit's layout, pit-loss economics and historical record.",
        "description": (
            "Geometry, corner-by-corner lap position and local heading change, "
            "mini-sector and marshal-sector boundaries, pit loss under green/SC/VSC, "
            "a reference lap, and historical outcomes in one evidence-labelled "
            "profile. Coordinate length is explicitly not presented as surveyed "
            "metres; absent elevation, width and DRS geometry are named rather "
            "than guessed. Use this for a race-preview track explainer."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_circuit_survey",
        "summary": "The circuit measured from the cars that drove it.",
        "description": (
            "What no public circuit map carries, measured from telemetry "
            "instead: the height profile with gradients and total climb; where "
            "overtakes actually happen, clustered into zones and merged across "
            "the timing line; how much of the lap is spent at full throttle and "
            "where the braking zones are, with entry and minimum speeds; the "
            "width of road the field used and the camber of it. DRS zones are "
            "included for seasons that had DRS and reported as a regulation "
            "change, not a weather excuse, for those that do not. Every figure "
            "names the laps and drivers behind it and declines rather than "
            "guesses when the samples cannot support it. Use for track "
            "explainers and previews that need real numbers, not an outline."),
        "params": {"year": _YEAR, "round": _ROUND},
        "required": ["year", "round"],
    },
    {
        "name": "f1_circuit_directory",
        "summary": "Every Formula 1 venue recorded in the historical results.",
        "description": (
            "A source-labelled directory of circuit ids, names, cities, countries "
            "and coordinates from 1950 to today. This is the discovery call for "
            "a historic venue; pass its id to f1_circuit_history for "
            "results, and use f1_circuit_profile with a year and round when the "
            "question needs that event's specific layout."),
        "params": {},
        "required": [],
    },
    {
        "name": "f1_circuit_history",
        "summary": "A Formula 1 venue's winners, pole conversion and records.",
        "description": (
            "Historical results at one circuit: every event count, recent winners "
            "and their starting positions, pole-to-win conversion, and the most "
            "successful drivers. Use f1_circuit_directory first to discover the "
            "stable circuit id; this is results history, so it does not assign a "
            "modern map to an older layout."),
        "params": {"circuit_id": _CIRCUIT_ID},
        "required": ["circuit_id"],
    },
]


def _source_status(**_):
    from .http import source_status
    return {"sources": source_status()}


def _race_events(year, round, **_):
    from .race import load
    return load(year, round).events()


def _turning_points(year, round, limit=10, **_):
    from .race import load
    return load(year, round).turning_points(limit=limit)


def _pace_changes(year, round, **_):
    from .race import load
    from .strategy import pace_changes
    return pace_changes(load(year, round))


def _retirement_risk(year, rounds, **_):
    from .race import load
    from .reliability import retirement_risk
    return retirement_risk([load(year, rnd) for rnd in sorted(set(rounds))])

def _story(year, round, **_):
    from .race import load
    return load(year, round).story()


def _brief(year, round, **_):
    from .narration import brief
    from .race import load
    race = load(year, round)
    return {"event": race.meeting.get("meeting_name"), "text": brief(race),
            "state": race.lifecycle}


def _results(year, round, session="Race", **_):
    from .race import load_session
    s = load_session(year, round, session)
    return {"session": s.name, "state": s.lifecycle, "results": s.results()}


def _sessions(year, round, **_):
    from .race import sessions
    return {"sessions": sessions(year, round)}


def _status(year, **_):
    from .schedule import status
    return status(year)


def _standings(year, kind="driver", **_):
    from .history import standings
    return standings(year, kind)


def _season_recap(year, **_):
    from .history import season_recap
    return season_recap(year)


def _career(driver_id, **_):
    from .history import career, milestones
    return {"career": career(driver_id), "milestones": milestones(driver_id)}


def _quality(year, round, session="Race", **_):
    from .race import load_session
    return load_session(year, round, session).quality_report()


def _tyres(year, round, fuel_model=None, **_):
    from .race import load
    from .strategy import circuit_abrasion, stint_degradation
    race = load(year, round)
    return {"stints": stint_degradation(race, fuel_model=fuel_model),
            "circuit_abrasion": circuit_abrasion(race, fuel_model=fuel_model)}


def _deletions(year, round, session="Race", **_):
    from .quality import lap_deletions
    from .race import load_session
    s = load_session(year, round, session)
    return {"session": s.name, "deletions": lap_deletions(s.race_control)}


def _running_order(year, round, **_):
    from .race import load
    race = load(year, round)
    return {"total_laps": race.total_laps, "order": race.running_order(),
            "position_changes": race.position_changes()}


def _battles(year, round, **_):
    from .race import load
    return {"battles": load(year, round).battles()}


def _archive_race(year, round, **_):
    from .archive import load_archive
    return load_archive(year, round).story()


def _title_margins(top=15, **_):
    from .history import title_margins
    return {"closest_titles": title_margins(top=int(top))}


def _season_shape(year, **_):
    from .history import season_shape
    return season_shape(year)


def _highlights(year, round, **_):
    from .feeds import overtake_hotspots
    from .race import load
    return {"hotspots": overtake_hotspots(load(year, round))[:10]}


def _title_race(year, runs=20000, as_of=None, **_):
    from .predict import championship_projection, title_scenarios
    return {"scenarios": title_scenarios(year, as_of=as_of),
            "projection": championship_projection(year, runs=int(runs), as_of=as_of)}


def _circuit_profile(year, round, **_):
    from .circuit import profile
    return profile(year, round)


def _circuit_survey(year, round, **_):
    from .race import load
    from .survey import survey
    return survey(load(year, round))


def _circuit_directory(**_):
    from .circuit import directory
    return directory()


def _circuit_history(circuit_id, **_):
    from .history import circuit_history
    return circuit_history(circuit_id)


_HANDLERS = {
    "f1_source_status": _source_status,
    "f1_race_events": _race_events,
    "f1_turning_points": _turning_points,
    "f1_pace_changes": _pace_changes,
    "f1_retirement_risk": _retirement_risk,
    "f1_race_story": _story,
    "f1_race_brief": _brief,
    "f1_session_results": _results,
    "f1_weekend_sessions": _sessions,
    "f1_season_status": _status,
    "f1_standings": _standings,
    "f1_season_recap": _season_recap,
    "f1_driver_career": _career,
    "f1_data_quality": _quality,
    "f1_tyre_wear": _tyres,
    "f1_deleted_laps": _deletions,
    "f1_running_order": _running_order,
    "f1_battles": _battles,
    "f1_archive_race": _archive_race,
    "f1_closest_titles": _title_margins,
    "f1_season_shape": _season_shape,
    "f1_highlights": _highlights,
    "f1_title_race": _title_race,
    "f1_circuit_profile": _circuit_profile,
    "f1_circuit_survey": _circuit_survey,
    "f1_circuit_directory": _circuit_directory,
    "f1_circuit_history": _circuit_history,
}

NAMES = tuple(spec["name"] for spec in _SPECS)


def _schema(spec: dict) -> dict:
    return {"type": "object", "properties": dict(spec["params"]),
            "required": list(spec["required"]), "additionalProperties": False}


def catalog(dialect: str = "mcp") -> list:
    """Tool definitions for every public capability, ready to hand to a model.

    *dialect* is ``"mcp"`` (default, ``{name, description, inputSchema}``) or
    ``"openai"`` (``{type: "function", function: {...}}``), which is also the
    shape Anthropic's Messages API and most agent frameworks accept after a
    trivial rename. Unknown dialects raise ``ValueError``.
    """
    if dialect not in ("mcp", "openai"):
        raise ValueError(
            f"unknown tool dialect {dialect!r} — use 'mcp' or 'openai'")
    out = []
    for spec in _SPECS:
        text = f"{spec['summary']} {spec['description']}"
        if dialect == "mcp":
            out.append({"name": spec["name"], "title": spec["summary"],
                        "description": text, "inputSchema": _schema(spec),
                        "outputSchema": {"type": "object", "properties": {
                            "result": {"type": "object"}}, "required": ["result"],
                            "additionalProperties": False},
                        "annotations": {"readOnlyHint": True, "destructiveHint": False,
                                        "idempotentHint": True, "openWorldHint": True}})
        else:
            out.append({"type": "function",
                        "function": {"name": spec["name"], "description": text,
                                     "parameters": _schema(spec)}})
    return jsonsafe(out)


def call(name: str, arguments: dict | None = None):
    """Run one catalogued tool by name and return its JSON-safe result.

    Unknown names raise ``LookupError`` naming the tools that do exist, and
    missing arguments raise ``TypeError`` naming the ones required — both so
    that a model reading the error can correct itself without the docs.
    """
    if not isinstance(name, str):
        raise TypeError("tool name must be a string")
    handler = _HANDLERS.get(name)
    if handler is None:
        raise LookupError(f"unknown tool {name!r} — available: "
                          f"{', '.join(NAMES)}")
    if arguments is not None and not isinstance(arguments, dict):
        raise TypeError("tool arguments must be an object")
    args = dict(arguments or {})
    spec = next(s for s in _SPECS if s["name"] == name)
    missing = [k for k in spec["required"] if k not in args]
    if missing:
        raise TypeError(f"{name} needs {', '.join(missing)} — required "
                        f"arguments are {', '.join(spec['required'])}")
    extra = [k for k in args if k not in spec["params"]]
    if extra:
        raise TypeError(f"{name} got unexpected argument(s) "
                        f"{', '.join(extra)} — it accepts "
                        f"{', '.join(spec['params'])}")
    for key, value in args.items():
        _validate(value, spec["params"][key], f"{name}.{key}")
    return jsonsafe(handler(**args))


def _validate(value, schema, path):
    kind = schema.get("type")
    matches = {"integer": isinstance(value, int) and not isinstance(value, bool),
               "number": isinstance(value, (int, float)) and not isinstance(value, bool),
               "object": isinstance(value, dict),
               "string": isinstance(value, str), "array": isinstance(value, list)}
    if not matches.get(kind, True):
        raise TypeError(f"{path} must be {kind}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{path} must be one of {schema['enum']}")
    if kind in ("integer", "number"):
        if kind == "number" and not math.isfinite(value):
            raise ValueError(f"{path} must be finite")
        if value < schema.get("minimum", value) or value > schema.get("maximum", value):
            raise ValueError(f"{path} is outside the allowed range")
    if kind == "object":
        properties = schema.get("properties", {})
        missing = [key for key in schema.get("required", []) if key not in value]
        if missing:
            raise TypeError(f"{path} needs {', '.join(missing)}")
        for key, item in value.items():
            if key not in properties:
                if schema.get("additionalProperties") is False:
                    raise TypeError(f"{path} got unexpected property {key!r}; accepts {', '.join(properties)}")
            else:
                _validate(item, properties[key], f"{path}.{key}")
    if kind == "array":
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", len(value)):
            raise ValueError(f"{path} has an invalid number of items")
        for i, item in enumerate(value):
            _validate(item, schema["items"], f"{path}[{i}]")
