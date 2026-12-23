#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

"""Build the documentation site — standard library, like everything else.

The site exists to be read by two audiences that want opposite things.
A person wants a tour; a retrieval system wants one page per question,
with the answer in the first two sentences, because that is the span it
extracts and it cites only a handful of sources. So each question here is
its own page and each page opens with the answer.

    python scripts/build_docs.py [outdir]      # default: site/

Output is not committed; ``.github/workflows/docs.yml`` builds and deploys
it to GitHub Pages on every push to main.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://jinsim.github.io/f1verse"
REPO = "https://github.com/jinsim/f1verse"
TAGLINE = ("The story layer for Formula 1 data — zero-dependency Python "
           "library and MCP server.")

sys.path.insert(0, str(ROOT / "src"))
from f1verse import _tools, _replay                                     # noqa: E402
from f1verse._version import __version__                       # noqa: E402


class Page:
    """One question, answered before anything else on the page."""

    def __init__(self, slug, title, question, answer, code, notes=(),
                 related=()):
        self.slug = slug            # "" for the index
        self.title = title          # browser tab / search result title
        self.question = question    # H1 — phrased the way people type it
        self.answer = answer        # 1-2 sentences, extractable on its own
        self.code = code
        self.notes = notes          # paragraphs of "why this is the answer"
        self.related = related

    @property
    def url(self):
        return f"{SITE}/{self.slug}/" if self.slug else f"{SITE}/"


PAGES = [
    Page(
        "f1-race-results-python",
        "Get Formula 1 race results in Python",
        "How do I get Formula 1 race results in Python?",
        "Install <code>f1verse</code> and call <code>load(year, round)</code>. "
        "It has no dependencies and needs no API key, client object or "
        "configuration — the results come back as plain dictionaries.",
        'pip install f1verse\n\n'
        '>>> import f1verse\n'
        '>>> race = f1verse.load(2026, 12)\n'
        '>>> race.results()[7]\n'
        "{'position': 8, 'abbr': 'HUL', 'team': 'Kick Sauber', 'gap': '+1 LAP', ...}",
        notes=[
            "Gaps follow the broadcast convention rather than raw arithmetic: a "
            "lapped car reads <code>+1 LAP</code>, not a time. That is a domain "
            "rule, not an option — getting it wrong is the most common way a "
            "generated results table becomes subtly false.",
            "Round numbers are 1-based within the season. If you only know "
            "“the last race”, resolve it first with "
            "<code>f1verse.status(2026)</code>.",
        ],
        related=["f1-race-json-one-call", "f1-results-final", "f1-qualifying-gaps"],
    ),
    Page(
        "f1-race-json-one-call",
        "A whole F1 race as JSON in one call",
        "How do I get an entire F1 race as JSON in one call?",
        "Call <code>race.story()</code>. One call returns results, lead "
        "changes, laps led, the event timeline, tyre stints, race pace and "
        "safety-car interruptions as a single JSON-safe dictionary.",
        'import json\n'
        'import f1verse\n\n'
        'race = f1verse.load(2026, 12)\n'
        'story = race.story()\n'
        'print(story["laps_led"])\n'
        'print(json.dumps(story, indent=2))',
        notes=[
            "Every public return value in f1verse is JSON-safe by construction, "
            "so nothing has to be coaxed out of a dataframe or a custom class "
            "before it reaches a template, a queue or a language model.",
            "<code>race_pace()</code> inside the story is a median with pit, "
            "safety-car and virtual-safety-car laps already excluded. Pace that "
            "includes a pit lap is not pace.",
        ],
        related=["f1-mcp-server", "f1-race-results-python", "grounded-f1-summaries"],
    ),
    Page(
        "f1-results-final",
        "Know when F1 results are final",
        "How do I know when Formula 1 results are final?",
        "Call <code>race.quality_report()</code>. It returns a lifecycle state "
        "— provisional, settled, final or corrected — alongside per-field "
        "completeness, the age of the fetched copy and a single "
        "<code>publishable</code> verdict.",
        '>>> race.quality_report()\n'
        "{'state': 'final',\n"
        " 'coverage': {'overall': 0.9955, 'sectors': 0.9824, 'compound': 1.0},\n"
        " 'source_age_seconds': 312,\n"
        " 'revisions': [],\n"
        " 'publishable': True}",
        notes=[
            "The chequered flag is not the classification. Scrutineering "
            "disqualifications and post-race penalties land hours later and "
            "<em>rewrite rows in place</em> — a result you fetched at the flag "
            "can be wrong by dinner without anything looking broken.",
            "This is why f1verse caches by mutability rather than blanket TTL. "
            "Laps and telemetry are immutable and cached forever; anything a "
            "steward can rewrite is cached only until the session is final.",
            "A cross-source check that could not run is reported as "
            "<code>skipped</code>, never as agreement. “Nothing was "
            "compared” and “nothing disagreed” must not produce "
            "the same verdict.",
        ],
        related=["f1-detect-result-changes", "f1-crosscheck-sources", "f1-schedule-pipeline"],
    ),
    Page(
        "f1-detect-result-changes",
        "Detect when an F1 result changes",
        "How do I detect that an F1 result changed after publication?",
        "Persist <code>race.snapshot()</code> and compare it later with "
        "<code>f1verse.diff(before, after)</code>. You get a field-level list "
        "of what the source rewrote — the input to a correction notice.",
        '>>> before = race.snapshot()          # hashed, comparable, JSON\n'
        '>>> after = race.refresh().snapshot()\n'
        '>>> f1verse.diff(before, after)\n'
        "{'changed': True,\n"
        " 'changes': [{'abbr': 'HAM', 'field': 'position', 'before': 4, 'after': None},\n"
        "             {'abbr': 'HAM', 'field': 'gap', 'before': '+8.1s', 'after': 'DSQ'}]}",
        notes=[
            "Every change to a cached body is journalled: "
            "<code>f1verse.revisions()</code> lists every source rewrite this "
            "install has observed, and <code>f1verse.vintage(record)</code> "
            "returns the superseded body when it was small enough to keep.",
            "There is deliberately no <code>as_of=</code> time travel. f1verse "
            "can tell you what it sees now and when it saw a value change; it "
            "cannot reconstruct a value nobody here ever fetched.",
        ],
        related=["f1-results-final", "f1-crosscheck-sources"],
    ),
    Page(
        "f1-crosscheck-sources",
        "Check F1 data for inconsistencies",
        "Which Formula 1 data checks actually ran?",
        "Call <code>race.crosscheck()</code> to see mismatches and skipped "
        "checks across OpenF1 endpoints. The checks currently compare data "
        "from one provider. Independent confirmation requires another source.",
        'import f1verse\n\n'
        'race = f1verse.load(2026, 12)\n'
        'report = race.crosscheck()\n'
        'print(report["mismatches"], report["skipped"])\n'
        'print(report["independent_origins_compared"])',
        notes=[
            "Sprints have no overtakes feed. A check that depends on that feed "
            "is marked <code>skipped</code>. A clean mismatch list alone "
            "cannot tell you which checks ran.",
            "Use <code>race.quality_report()</code> to inspect coverage, source "
            "age and the status of the classification before publishing.",
        ],
        related=["f1-results-final", "f1-detect-result-changes"],
    ),
    Page(
        "f1-undercut-analysis",
        "Judge whether an F1 undercut worked",
        "How do I tell whether an undercut worked, in code?",
        "Call <code>f1verse.pit_exchanges(race)</code>. It pairs the stops that "
        "actually traded track position and returns a verdict per exchange, "
        "with neutralised laps excluded.",
        '>>> f1verse.pit_exchanges(race)[0]\n'
        "{'attacker': 'RUS', 'defender': 'LEC', 'verdict': 'undercut', ...}",
        notes=[
            "A stop under a safety car is not an undercut, and counting it as "
            "one inflates every strategy summary built on top. Neutralised laps "
            "are excluded by default rather than behind a flag.",
            "What an undercut is worth is track-specific: "
            "<code>f1verse.circuit_profile(2026, 13)</code> reports pit loss "
            "split by track state — <code>{'normal': 25.43, 'sc': 16.11, "
            "'vsc': 18.4}</code>.",
        ],
        related=["f1-race-json-one-call", "f1-race-results-python"],
    ),
    Page(
        "f1-qualifying-gaps",
        "Formula 1 qualifying results and gaps in Python",
        "How do I get F1 qualifying results with the right gaps?",
        "Call <code>f1verse.load_session(year, round, \"Qualifying\")</code>. "
        "Gaps are measured to the fastest lap <em>of that segment</em>, and "
        "each driver carries the segment they were eliminated in.",
        '>>> q = f1verse.load_session(2026, 12, "Qualifying")\n'
        '>>> q.results()[0]\n'
        "{'abbr': 'NOR', 'q1': 72.695, 'q1_gap': 0.085, 'q3': 71.163,\n"
        " 'q3_gap': 0.0, 'best': 71.163, 'eliminated_in': None, ...}\n"
        '>>> q.segments()["q1"]["cut_margin"]\n'
        "0.022",
        notes=[
            "A single “gap to leader” column misreports qualifying: "
            "the pole-sitter above was 0.085 s off the fastest time in Q1. Each "
            "kind of session gets the classification it actually has.",
            "<code>f1verse.sessions(year, round)</code> lists what a weekend "
            "contained, in order — the valid inputs to "
            "<code>load_session</code>. A sprint loads as a race; sprint "
            "qualifying loads as qualifying.",
        ],
        related=["f1-race-results-python", "f1-race-json-one-call"],
    ),
    Page(
        "f1-schedule-pipeline",
        "Run an F1 data pipeline on a schedule",
        "How do I run a Formula 1 pipeline on a schedule without double-posting?",
        "Call <code>f1verse.due(year, processed=[...])</code>. It returns "
        "sessions that have finished, settled past the flag, and are not in the "
        "list of session keys you have already handled.",
        'import f1verse\n\n'
        'season = f1verse.status(2026)\n'
        'print(season["latest_race"])\n'
        'if season["next"] is not None:\n'
        '    print(season["next"], season["next_in_hours"])\n'
        'processed = []  # restore saved session keys here\n'
        'for race in f1verse.due(2026, processed=processed):\n'
        '    print(race["session_key"])',
        notes=[
            "The settle window is the point: a session that ended two minutes "
            "ago is not ready to publish. Keeping the processed list on your "
            "side means nothing publishes twice and nothing is missed after "
            "downtime, without f1verse holding state for you.",
            "Zero dependencies makes this cheap to host — the whole library "
            "fits in a small serverless function with no build step and no "
            "compiled wheels.",
        ],
        related=["f1-results-final", "f1-mcp-server"],
    ),
    Page(
        "grounded-f1-summaries",
        "Write F1 race summaries an LLM cannot make up",
        "How do I generate F1 race summaries without hallucinated numbers?",
        "Use <code>f1verse.fact_catalog(facts)</code> to bind claim IDs to exact "
        "sentences. A generator selects IDs; Python renders them. "
        "<code>verify</code> rejects unverified prose and reassigned values.",
        '>>> facts = f1verse.race_facts(race)\n'
        '>>> f1verse.brief(race)            # templates only, no model, no cost\n'
        "'Dutch Grand Prix, 72 laps at Zandvoort. Lando Norris (McLaren) won. ...'\n"
        '>>> f1verse.verify(draft, facts)\n'
        "{'ok': False, 'unverified_claims': [...], ...}",
        notes=[
            "Models never calculate race facts here. Narration receives "
            "preformatted structured facts. Generated selections return JSON "
            "with a fact_ids list. Token membership alone cannot validate "
            "which driver a number belongs to; arbitrary prose is not verified.",
            "<code>brief()</code> is also the fallback when generation fails "
            "verification. A plain sentence is always better than a wrong one.",
        ],
        related=["f1-mcp-server", "f1-race-json-one-call"],
    ),
    Page(
        "f1-championship-probability",
        "Calculate F1 championship win probability in Python",
        "How do I calculate F1 title win probability?",
        "Call <code>f1verse.championship_projection(year)</code>. It plays the "
        "remaining rounds out thousands of times, resampling each driver from "
        "the positions they have actually finished in, and returns a title "
        "probability with the evidence it stands on.",
        'import f1verse\n\n'
        'window = f1verse.title_scenarios(2026, as_of=12)\n'
        'print(window["max_points_available"])\n'
        'model = f1verse.championship_projection(2026, as_of=12, seed=0)\n'
        'print(model.get("not_modelled", []))\n'
        'print(model.get("drivers", []))',
        notes=[
            "This example replays round 12 using today’s corrected data. "
            "Drivers without enough finishes appear under <code>not_modelled</code>. "
            "Probabilities apply to the modelled field only. "
            "Omit <code>as_of</code> for the latest standings. When the "
            "season is over a settled projection returns a champion and "
            "has no driver probabilities. For both championships, see "
            '<a href="../f1-season-recap/">the season recap</a>.',
            "Two questions, kept apart on purpose. "
            "<code>title_scenarios</code> answers <em>can this still "
            "happen</em> — maximum points remaining is a fixed number, so that "
            "is arithmetic, not a forecast. "
            "<code>championship_projection</code> answers <em>how likely</em>. "
            "Printing one as the other is how a projection ends up implying "
            "somebody is eliminated when the maths says otherwise.",
            "A simulated finish is resampled from that driver's own results, "
            "not drawn from a curve around their average. The difference "
            "decides championships: alternating wins and retirements is a "
            "different proposition from finishing fourth every weekend, and "
            "the mean cannot tell them apart. Retirements fire at each "
            "driver's measured rate and sprints score on their own table.",
            "Every run re-draws the driver's level first, bootstrapping their "
            "results before playing the season against that version of them. "
            "Twelve races is a small sample, and treating it as settled is how "
            "a forecast becomes more confident than anyone should be.",
            "<code>f1verse.backtest_projection()</code> replays the model on "
            "finished seasons at selectable checkpoints, returning proper scores, "
            "a same-case baseline, interval coverage and excluded cases. This "
            "uses current corrected sources, not an issued-forecast ledger.",
        ],
        related=["f1-race-json-one-call", "f1-undercut-analysis", "f1-mcp-server"],
    ),
    Page(
        "f1-tyre-degradation",
        "Measure F1 tyre degradation in Python",
        "How do I measure F1 tyre degradation from race data?",
        "Call <code>f1verse.stint_degradation(race)</code> for raw clean-lap "
        "trends and labelled fuel-scenario corrections. For 2026 onward, "
        "corrected wear is unavailable without an explicit fuel model.",
        '>>> f1verse.stint_degradation(race)[3]\n'
        "{'raw_trend_s_per_lap': ..., 'degradation_s_per_lap': None,\n"
        " 'reason': '2026+ fuel and energy effects are not calibrated', ...}\n"
        '>>> f1verse.circuit_abrasion(race)\n'
        "{'factor': None, 'verdict': 'unknown', ...}",
        notes=[
            "Fuel is not observed. Legacy and caller-supplied coefficients are "
            "assumptions; their sensitivity range is not a confidence interval. "
            "Raw pace changes can also reflect traffic and energy deployment.",
            "Pit, safety-car and traffic laps are excluded, and a stint with too "
            "few clean laps left returns "
            "<code>{'degradation_s_per_lap': None, 'reason': 'too few clean "
            "laps'}</code> rather than a rate fitted to noise. Every number "
            "carries its sample count.",
            "<code>f1verse.tyre_outlook(race)</code> projects the same rates "
            "forward to a pace threshold under a constant-trend scenario. "
            "It does not measure physical tyre life.",
        ],
        related=["f1-undercut-analysis", "f1-race-json-one-call", "f1-results-final"],
    ),
    Page(
        "f1-deleted-lap-times",
        "Find F1 lap times deleted by the stewards",
        "How do I find F1 lap times that were deleted by the stewards?",
        "Call <code>f1verse.lap_deletions(messages)</code>, or the "
        "<code>f1_deleted_laps</code> tool. It returns every deletion race "
        "control announced — car, time, reason — and whether the deletion still "
        "stands after any reinstatement.",
        '>>> f1verse.call_tool("f1_deleted_laps",\n'
        '...     {"year": 2026, "round": 12, "session": "Qualifying"})["deletions"][0]\n'
        "{'car_number': 55, 'lap_time': '1:25.773',\n"
        "  'reason': 'TRACK LIMITS AT TURN 3 LAP 3', 'stands': True,\n"
        "  'date': '2026-08-22T14:04:59+00:00'}",
        notes=[
            "A reinstated lap is reported with the reversal visible rather than "
            "quietly dropped. The fact that a time was struck and then given "
            "back is part of the record, not noise to clean up.",
            "Check this before treating a fastest lap or a qualifying position "
            "as settled — a deletion changes a classification without the "
            "classification looking any different.",
        ],
        related=["f1-results-final", "f1-qualifying-gaps", "f1-detect-result-changes"],
    ),
    Page(
        "f1-live-timing-python",
        "Read the F1 live timing feed in Python",
        "How do I read the Formula 1 live timing feed in Python?",
        "Use <code>f1verse.sources.liveclient.LiveFeed</code>. It speaks the "
        "official SignalR feed over a WebSocket implemented in the standard "
        "library — no websocket package, no SignalR client, no browser.",
        'from f1verse.sources import liveclient\n\n'
        'with liveclient.LiveFeed() as feed:\n'
        '    for topic, patch, stamp in feed.messages():\n'
        '        ...\n\n'
        'liveclient.run("session-{n}.jsonl")   # record, rotate, reconnect',
        notes=[
            "Connecting takes three undocumented courtesies: the load balancer "
            "issues its affinity cookie only to a pre-flight request and rejects "
            "sockets arriving without it, the service expects the official "
            "application's user agent, and a subscription sent without an "
            "invocation id is accepted silently and never answered. All three "
            "are handled here so no caller has to rediscover them.",
            "Recordings carry a millisecond arrival stamp per frame, which is "
            "the difference between an archive and a screenshot — "
            "<code>replay()</code> can then run a session at true speed. "
            "Recordings are local working data; nothing is redistributed.",
            "The raw stream is not a lap table. "
            "<code>f1verse.sources.timing.laps_from_stream()</code> rebuilds "
            "honest laps from it, because arrival order lies: sector times land "
            "after the next lap has begun, and qualifying carries phantom lap "
            "times that are really the gap between two runs.",
        ],
        related=["f1-schedule-pipeline", "f1-results-final", "f1-mcp-server"],
    ),
]

MCP_PAGE = Page(
    "f1-mcp-server",
    "Formula 1 MCP server",
    "How do I give an AI agent access to Formula 1 data?",
    "Connect an MCP client with <code>uvx --from f1verse f1verse-mcp</code> for data "
    "tools. The repository also includes an agent skill for analysis instructions; "
    "installing the skill and connecting MCP are separate steps.",
    '{\n'
    '  "mcpServers": {\n'
    '    "f1verse": {"command": "uvx", "args": ["--from", "f1verse", "f1verse-mcp"]}\n'
    '  }\n'
    '}',
    notes=[
        'The <a href="https://github.com/jinsim/f1verse/blob/main/.agents/skills/f1verse/SKILL.md">'
        'f1verse skill</a> works with Python or a connected MCP server. Codex '
        'discovers it under <code>.agents/skills/f1verse</code> in a checkout. '
        'For other projects, install the directory as a user skill. '
        'The skill does not connect a server or provide upstream access.',
        'When advertised by the installed version, <code>resources/list</code> '
        'exposes <code>f1verse://guide</code> and the current catalogue; '
        '<code>prompts/list</code> exposes race-brief and strategy-review workflows. '
        'These discovery calls do not fetch race data. The official MCP registry '
        'name is <code>io.github.jinsim/f1verse</code>; a skill is distributed separately.',
        "A catalogue a model can actually choose from, not eighty "
        "near-duplicates. The server tells the client to resolve vague "
        "references with "
        "<code>f1_season_status</code> first, and to check "
        "<code>f1_data_quality</code> before calling a fresh result final.",
        "For any other LLM pipeline, the library emits the same catalogue "
        "itself: <code>f1verse.tools()</code> for MCP-dialect schemas, "
        "<code>f1verse.tools(\"openai\")</code> for function-calling schemas, "
        "and <code>f1verse.call_tool(name, arguments)</code> to execute one. "
        "There is one catalogue behind both, so they cannot drift.",
        "Errors are written for the caller that has to fix them without "
        "reading this page: an unknown tool name lists the real ones, a "
        "missing argument names it, an unexpected argument names what is "
        "accepted.",
    ],
    related=["f1-race-json-one-call", "f1-results-final", "grounded-f1-summaries"],
)

PAGES.append(Page(
    "f1-evidence-methods", "Evidence-linked F1 events and forecast evaluation",
    "How do I inspect the evidence behind an F1 turning point?",
    "Call <code>race.events()</code> for stable IDs and source references, "
    "or <code>race.turning_points()</code> for ranked retrospective candidates. "
    "Observed changes and causal effects remain distinct.",
    'import f1verse\n\n'
    'race = f1verse.load(2026, 12)\n'
    'print(race.events())\nprint(race.turning_points(limit=5))\n'
    'print(f1verse.pace_changes(race))',
    notes=["Pace shifts use future clean laps and never cross excluded-lap "
           "boundaries. They do not identify a cause. Ranking weights are "
           "editorial heuristics, not probabilities.",
           "Forecast evaluations include proper scores, interval coverage and "
           "failed cases. Multiple checkpoints in one season are dependent.",
           "Source availability and stale fallbacks are visible. "
           "See METHODOLOGY.md in the repository for assumptions and references."],
    related=["f1-results-final", "grounded-f1-summaries", "f1-championship-probability"],
))

PAGES.append(Page(
    "f1-season-recap", "F1 season results in Python",
    "How did the F1 season finish?",
    "Use <code>f1verse.season_recap(year)</code> for Grand Prix winners, "
    "driver and constructor standings, and the points between first and second. "
    "Read <code>status</code> and <code>coverage</code> before calling a table final.",
    'import f1verse\n\n'
    'recap = f1verse.season_recap(2026)\n'
    'if recap["status"] == "complete":\n'
    '    for key in ("drivers", "constructors"):\n'
    '        table = recap[key]\n'
    '        print(key, table["round"], table["margin_points"])\n'
    'else:\n'
    '    print(recap["status"], recap["coverage"])',
    notes=[
        'Use f1verse 0.16.0 or later. Run <code>python -m pip install --upgrade f1verse</code>. '
        'MCP clients can discover <code>f1_season_recap</code> with '
        '<code>tools/list</code> and pass <code>{"year": 2026}</code>.',
        'The calendar, winners and both tables come from Jolpica. A missing '
        'winner or an out-of-date table can leave the recap incomplete. '
        'A zero margin means a tie on points. Keep the published order.',
        'To compare any two drivers, run '
        '<code>python examples/compare_drivers.py 2026 ANT VER</code> from a '
        '<a href="https://github.com/jinsim/f1verse/tree/main/examples">source checkout</a>. '
        'The report shows how many Grands Prix each won, which rounds they won, '
        'and the gap in championship points.',
        'For 2026, compare the margins with the '
        '<a href="https://www.formula1.com/en/results/2026/drivers">driver</a> '
        'and <a href="https://www.formula1.com/en/results/2026/team">team</a> '
        'classifications. Use <code>season_shape(2026)</code> to trace changes '
        'in the drivers’ lead round by round.',
    ],
    related=["f1-championship-probability", "f1-schedule-pipeline", "f1-mcp-server"],
))

PAGES.append(Page(
    "f1-race-replay", "Interactive F1 lap chart in Python",
    "How do I replay a Formula 1 race lap by lap?",
    "Use <code>replay_html(race)</code> to save an interactive chart of lap "
    "starts, tyre stints and race events in one local HTML file. It works "
    "offline once the race has loaded. Requires f1verse 0.16.0 or later.",
    'from pathlib import Path\n'
    'import f1verse\n\n'
    'race = f1verse.load(2026, 12)\n'
    'with Path("dutch.html").open("x", encoding="utf-8") as out:\n'
    '    out.write(f1verse.replay_html(race))',
    notes=[
        'Install with <code>python -m pip install --upgrade f1verse</code>. Try the '
        '<a href="../#replay">fictional replay</a> or run '
        '<code>python -m f1verse demo</code> without fetching a race.',
        'For a Grand Prix from 2023 onwards, you can also run '
        '<code>python -m f1verse replay 2026 12 -o dutch.html</code>. '
        'Choose a new filename and open it in a browser with JavaScript enabled. '
        'Keep files containing timing data local.',
        'Select a driver, then use the lap slider or the arrow keys to follow '
        'their position. The chart ranks observed starts of each numbered lap. '
        'Ties leave gaps. Open the classification below the chart to see who finished first.',
    ],
    related=["f1-race-json-one-call", "f1-results-final", "f1-season-recap"],
))

ALL = [MCP_PAGE] + PAGES
BY_SLUG = {p.slug: p for p in ALL}

ASSETS = ROOT / "scripts" / "docs"


def strip_tags(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def head(page: Page, description: str, jsonld: list) -> str:
    blocks = "\n".join(
        f'<script type="application/ld+json">{json.dumps(b)}</script>'
        for b in jsonld)
    viewer = ("" if page.slug else
              '<link rel="stylesheet" href="replay.css"><script defer src="replay.js"></script>')
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(page.title)} · f1verse</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{page.url}">
<meta property="og:title" content="{html.escape(page.title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:url" content="{page.url}">
<meta property="og:type" content="article">
<meta name="twitter:card" content="summary">
{viewer}
<link rel="stylesheet" href="{'../' if page.slug else ''}docs.css">
<script defer src="{'../' if page.slug else ''}docs.js"></script>
{blocks}
</head><body class="{'guide' if page.slug else 'home'}">
<a class="skip" href="#main">Skip to content</a>
<header class="top wrap">
  <a class="name" href="{'../' if page.slug else './'}">
    <svg aria-hidden="true" width="42" height="30" viewBox="0 0 42 30" fill="none" stroke-width="4.5">
      <path stroke="currentColor" d="M1 6h10l13 18h13M0 15h17M24 15h16"/>
      <path stroke="var(--signal)" d="M0 24h10L25 6h17"/>
    </svg>f1verse</a>
  <nav aria-label="Site">
    <a href="{'../' if page.slug else ''}#start">Examples</a>
    <a href="{'../' if page.slug else ''}#guides">Guides</a>
    <a href="{'../' if page.slug else ''}{MCP_PAGE.slug}/">MCP server</a>
    <a href="https://pypi.org/project/f1verse/">PyPI</a>
    <a href="{REPO}">GitHub</a>
  </nav>
</header>
<main id="main" class="wrap">"""


def footer(prefix: str = "") -> str:
    return f"""
</main>
<footer class="wrap">
<nav aria-label="Resources">
<strong>f1verse {__version__}</strong>
<a href="{REPO}/blob/main/LICENSE">Apache-2.0</a>
<a href="{REPO}/blob/main/METHODOLOGY.md">Methods</a>
<a href="{REPO}/blob/main/.agents/skills/f1verse/SKILL.md">Agent skill</a>
<a href="{REPO}/blob/main/CONTRIBUTING.md">Contribute</a>
<a href="{prefix}barlow-OFL.txt">Font license</a>
<a href="{prefix}llms.txt">llms.txt</a>
</nav>
<p>Unofficial fan project. Not affiliated with Formula 1, FIA, FOM or any F1 team.
F1, FORMULA 1 and related marks are trademarks of Formula One Licensing BV.
The library fetches data at runtime. No timing feeds or media are bundled.</p>
</footer>
</body></html>"""


def faq_entry(page: Page) -> dict:
    return {"@type": "Question", "name": page.question,
            "acceptedAnswer": {"@type": "Answer",
                               "text": strip_tags(page.answer)}}


def render_page(page: Page) -> str:
    description = strip_tags(page.answer)
    jsonld = [
        {"@context": "https://schema.org", "@type": "FAQPage",
         "url": page.url, "mainEntity": [faq_entry(page)]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList",
         "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": "f1verse",
              "item": f"{SITE}/"},
             {"@type": "ListItem", "position": 2, "name": page.title,
              "item": page.url}]},
    ]
    parts = [head(page, description, jsonld),
             '<a class="back" href="../#guides">All guides</a>',
             f"<h1>{html.escape(page.question)}</h1>",
             f'<p class="answer">{page.answer}</p>',
             f"<pre><code>{html.escape(page.code)}</code></pre>"]
    for note in page.notes:
        parts.append(f'<p class="note">{note}</p>')
    related = [BY_SLUG[s] for s in page.related if s in BY_SLUG]
    if related:
        parts.append("<h2>Related</h2><ul class='q'>")
        for rel in related:
            parts.append(f'<li><a href="../{rel.slug}/">{html.escape(rel.question)}'
                         f'</a></li>')
        parts.append("</ul>")
    parts.append(footer("../"))
    return "\n".join(parts)


GUIDE_GROUPS = {
    "Seasons and titles": ["f1-season-recap", "f1-championship-probability",
                           "f1-schedule-pipeline"],
    "Races and strategy": ["f1-race-replay",
                           "f1-race-results-python", "f1-race-json-one-call",
                           "f1-qualifying-gaps", "f1-undercut-analysis",
                           "f1-tyre-degradation", "f1-live-timing-python"],
    "Evidence and corrections": ["f1-results-final", "f1-crosscheck-sources",
                                 "f1-deleted-lap-times", "f1-detect-result-changes",
                                 "f1-evidence-methods"],
    "Agents and reporting": ["f1-mcp-server", "grounded-f1-summaries"],
}


def render_index() -> str:
    index = Page("", "Formula 1 analysis in Python and MCP", "", "", "")
    description = (
        "Replay a Formula 1 race, explore season results and check the data "
        "with f1verse, a zero-dependency Python library and MCP server.")
    jsonld = [
        {"@context": "https://schema.org", "@type": "SoftwareSourceCode",
         "name": "f1verse", "description": TAGLINE, "url": f"{SITE}/",
         "codeRepository": REPO, "programmingLanguage": "Python",
         "runtimePlatform": "Python 3.9+", "version": __version__,
         "license": "https://www.apache.org/licenses/LICENSE-2.0",
         "applicationCategory": "DeveloperApplication",
         "keywords": ("Formula 1, F1, motorsport, telemetry, race analysis, "
                      "MCP server, LLM tools, zero dependency")},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "url": f"{SITE}/",
         "mainEntity": [faq_entry(p) for p in ALL]},
    ]
    home = (ASSETS / "home.html").read_text()
    parts = [head(index, description, jsonld),
             home.replace("<!-- replay -->", _replay._fragment(_replay._demo()))]
    for group, slugs in GUIDE_GROUPS.items():
        parts.append(f'<section class="group"><h3>{group}</h3><ul class="q">')
        for slug in slugs:
            page = BY_SLUG[slug]
            parts.append(
                f'<li><a href="{slug}/">{html.escape(page.question)}'
                f'<span class="summary">{page.answer}</span></a></li>')
        parts.append("</ul></section>")
    parts += ['<p id="empty" hidden>No matching guides. Try “race”, “tyre” or “MCP”.</p>',
              '</section>', footer()]
    return "\n".join(parts)


def render_llms_txt() -> str:
    return (ROOT / "llms.txt").read_text()


def render_llms_full() -> str:
    """One fetch, whole library — the shape an agent actually wants."""
    tools = _tools.catalog("mcp")
    out = [f"# f1verse {__version__} — complete reference for language models",
           "", f"> {TAGLINE} Source: {REPO} · Site: {SITE}/", "",
           "## Tool catalogue", "",
           "Available over MCP (`uvx --from f1verse f1verse-mcp`) and in-process via",
           "`f1verse.tools()` / `f1verse.call_tool(name, arguments)`.", ""]
    for tool in tools:
        required = ", ".join(tool["inputSchema"]["required"]) or "none"
        out += [f"### {tool['name']}", "", tool["description"], "",
                f"Required arguments: {required}", "",
                "```json", json.dumps(tool["inputSchema"], indent=2), "```", ""]
    out += ["## Questions and answers", ""]
    for page in ALL:
        out += [f"### {page.question}", "", strip_tags(page.answer), "",
                "```python", page.code, "```", ""]
        out += [strip_tags(n) for n in page.notes] + [""]
    out += ["## README", "", (ROOT / "README.md").read_text(),
            "", "## Repository map and invariants", "",
            (ROOT / "AGENTS.md").read_text()]
    return "\n".join(out)


def build(outdir: pathlib.Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / ".nojekyll").write_text("")
    for asset in ("docs.css", "docs.js", "barlow-semi-condensed.woff2", "barlow-OFL.txt"):
        (outdir / asset).write_bytes((ASSETS / asset).read_bytes())
    for asset in ("replay.css", "replay.js"):
        (outdir / asset).write_text(_replay._asset(asset), encoding="utf-8")
    (outdir / "demo.html").write_text(_replay._document(_replay._demo()), encoding="utf-8")
    (outdir / "index.html").write_text(render_index())
    for page in ALL:
        directory = outdir / page.slug
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "index.html").write_text(render_page(page))
    (outdir / "llms.txt").write_text(render_llms_txt())
    (outdir / "llms-full.txt").write_text(render_llms_full())
    (outdir / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\n"
        f"Sitemap: {SITE}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{p.url}</loc></url>" for p in [
        Page("", "", "", "", "")] + ALL)
    (outdir / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f'{urls}</urlset>')
    print(f"built {len(ALL) + 1} pages into {outdir}")


if __name__ == "__main__":
    build(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "site"))
