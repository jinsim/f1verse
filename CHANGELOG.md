# Changelog

Versions follow [semantic versioning](https://semver.org). Published
releases are immutable; a fix ships as a new patch version.

## 0.16.0 (2026-12-23)

- Add `replay_html`, an interactive lap chart for modern races and sprints.
  Use `python -m f1verse demo` offline or `python -m f1verse replay YEAR ROUND`.
- Add `season_recap` and `f1_season_recap` for a season's Grand Prix winners,
  both championship tables and points gaps. Coverage distinguishes upcoming
  races, missing results, stale sources and standings that lag the calendar.
  Historical shared wins and unranked standings entries retain their source
  meaning, and the constructors' championship starts in 1958.
- Count classified lapped cars as finishers in career statistics and forecast
  samples. Exclude non-starters from starts and refresh career results hourly.
- Expire calendars used for title scenarios and projections, report gaps in
  source coverage and resolve final points ties in classification order.
- Keep the published order on ties in `season_shape`, preserve missing
  checkpoints and withhold final margins until the season is complete.
- Accept a completed current year in backtests and title-margin rankings.
  Expose the same optional replay round (`as_of`) in the MCP title tool.
- Add searchable guides, worked Python examples and a season recap guide.
  Fix the structured license metadata and describe same-provider checks.

## 0.15.0

### Agent workflows

- Add the repository-discoverable `f1verse` agent skill for evidence-backed
  analysis through Python or a connected MCP server. The README separates
  skill installation, server connection and registry publication.
- MCP adds offline `f1verse://guide` and catalogue resources, plus `race-brief`
  and `strategy-review` prompts. Tool definitions still come from `_tools.py`.
  Validate JSON-RPC envelopes and reject non-JSON numeric constants without
  interrupting subsequent requests.
- `f1_tyre_wear` accepts an explicit `fuel_model` scenario with validated
  units, required coefficients and finite nonnegative numbers. Its description
  states the same era limits as the Python API.

### Release operations

- Serialize package, registry and documentation deployments without cancelling
  a cutover. Bound job durations and keep build artifacts for three days.
- Validate both distributions before publishing. The registry checks out the
  released commit and verifies that its exact package version is on PyPI.
  The tag's publish gate replaces the duplicate standalone tag gate; the
  Python 3.9/3.12 release test matrix remains required.
- Pin test runners to Ubuntu 24.04, which provides Python 3.9 binaries;
  Ubuntu 26.04 is not supported by that interpreter's runner builds.
- Ordinary CI runs deterministic checks; the full network-backed Python
  3.9/3.12 matrix remains mandatory before publication. A release-specific
  source-validation environment can delay that matrix during an upstream
  live-session access blackout without running an idle worker.

### Evidence and analysis

- `race_events`, `Race.events` and `f1_race_events` add stable event IDs,
  content revisions, duplicate-safe replay and per-source evidence. The
  timeline retains its existing fields and adds evidence metadata.
- `turning_points`, `Race.turning_points` and `f1_turning_points` rank
  retrospective candidates with explicit heuristic weights, not causal effects.
- `pace_changes` and `f1_pace_changes` detect persistent clean-stint pace shifts
  without crossing missing/excluded laps or claiming the cause.
- `retirement_risk` and `f1_retirement_risk` report descriptive all-cause survival
  with finishers censored, exposure, excluded cases and dependence caveats.
- `forecast_scores` adds proper probability scores and calibration.
  `backtest_projection` supports multiple checkpoints, same-case baselines,
  interval scores and explicit failed/incomplete cases. Forecast replays use
  corrected current sources and are not issued-forecast records.
- Projection retirement uncertainty uses a stated Beta prior; sprint outcomes
  are drawn separately. Empty/incomplete samples are explicit. Title eligibility
  accounts for the historical fastest-lap bonus and 2021 sprint points.
- Default grid/circuit base rates no longer read races after the forecast cutoff.

### Correctness and access

- `configure_source`, `source_status` and `f1_source_status` add memory-only
  source HTTP headers and safe, actionable access diagnostics. No login, token
  renewal or WebSocket authentication is implied. Stale-on-error is visible
  across restarts and blocks publication; optional missing feeds remain distinct
  from empty datasets.
- Live and force-refresh TTLs cover all session feeds. Growing cached bodies are
  fetched again before immutable promotion. Minute budgets count retries and
  host pacing respects OpenF1's minute limit and FIA's crawl delay.
- `fact_catalog` binds narration IDs to exact facts. Generated selections are
  rendered by Python; incorrect driver/value associations and unverified prose
  are rejected even when their tokens appear in the facts. Cached drafts are
  checked again and generation is capped at two attempts.
- Corrected tyre wear for 2026+ requires an explicit caller fuel scenario;
  raw trends, assumptions and parameter sensitivity remain inspectable.
  Tyre outlook is labelled as a scenario, not physical life or a calibrated
  prediction interval. The running-pace filter now advances its mean correctly.
- Crosschecks label internal versus same-provider endpoint comparisons and skip
  sector-sum checks with no comparable observations. Telemetry does not label
  obsolete DRS values as observed 2026 energy/aero modes.
- MCP negotiates its supported version, validates input values, survives malformed
  messages and advertises output envelopes and read-only annotations.
- `pytest --offline` runs deterministic checks without fetching the reference
  race. `METHODOLOGY.md` documents assumptions, scientific references and limits.

## 0.14.0

**A circuit stops being a name on a calendar: f1verse now publishes what a
track is, measures it from the cars that drove it, and says out loud when the
two disagree.**

### Circuits

Three layers, deliberately kept apart so a reader can always tell a curated
fact from a measurement:

- **`circuit_facts`** returns published facts for a circuit, or `None` — a
  circuit nobody has curated yet says so rather than inventing a length.
- **`circuit_survey`** measures a circuit from the telemetry of one of its
  races, so the number has a race behind it.
- **`circuit_audit`** compares the two and reports the gap. Publishing a
  figure the cars contradict is the failure this exists to prevent.

Around them: `circuit_directory` (every venue in the historical results),
`circuit_review` (what a fresh sweep of the official pages would change),
`circuit_facts_stale` (curated entries nobody has checked for longer than a
season), and `layout_diagnostics`, which describes a trace without inventing
physical measurements it cannot support.

New MCP tools: `f1_circuit_directory`, `f1_circuit_history`,
`f1_circuit_profile`, `f1_circuit_survey`.

### Fixed

- **FIA documents returned the wrong season, silently.** That site picks a
  season by an opaque id and ignores the year in the URL, so a stale id
  answered a 2026 request with 2025's documents — a full page, HTTP 200, no
  error anywhere. Season ids are now explicit and an unknown year raises
  instead of falling back to a default.
- **`fia.documents()` only ever indexed one event.** A season landing page
  shows the most recent event alone, so what claimed to be a season index was
  a single weekend. It now walks the event list, and every row carries the
  `event` it came from. Pass `event="dutch"` to scope it back to one. The new
  `fia.events()` lists them.

### Release safety

`scripts/release_check.py` runs on every pull request and again on the tag,
where publication waits on it. It reads the last release tag's public surface
with `ast` — no install, no network — and refuses a version bump smaller than
the change requires: removing a name demands major, adding one demands minor,
and an unchanged surface demands nothing. It also refuses a surface change
that `CHANGELOG.md` does not mention by name.

Tree hygiene moved into `tests/test_public_boundary.py`, which now also
rejects localised prose in the public tree and enforces the zero-dependency
rule on the syntax tree — an import guarded by `except ImportError` still
being the documented way to accept an optional value.

## 0.13.1

### Fixed

- **Python 3.9 compatibility.** Postpone evaluation of the historical-title
  type annotations, matching the declared Python support floor and the rest of
  the package.

## 0.13.0

**The library learns to answer "who wins the title" — and, separately,
"who still can" — under the adoption-friendly Apache-2.0 license.**

### License

f1verse moves from MIT to **Apache-2.0**. Versions up to and including
0.12.0 remain available under MIT; Apache-2.0 applies from this release.
Both are OSI-approved and allow private and commercial use. Apache-2.0 adds
explicit patent terms and a clear notice mechanism while keeping adoption
friction low: products and hosted services can build on f1verse without a
source-disclosure requirement.

The license covers this source code only. The Formula 1 data f1verse reads
over the network belongs to its rights holders and is subject to their
terms, not to ours.

### Two questions, deliberately kept apart

- **`title_scenarios(year)`.** Maximum points still available is a fixed
  number, so whether a driver is mathematically out is arithmetic, not
  opinion. This returns that: the gap to the leader, whether it is still
  bridgeable, and the average haul per remaining round it would take. No
  model, no probability, no hedging.
- **`championship_projection(year)`.** The rest of the season played out
  thousands of times. Each remaining round draws every driver a finishing
  position, ranks those draws into a real order, awards points — race and
  sprint tables both — and breaks ties the way the regulations do: on
  wins, then second places.

Conflating the two is how a projection ends up implying a driver is
eliminated when the arithmetic says otherwise, so they are separate calls
and a new invariant says to keep them that way.

### Where a simulated finish comes from

Not a bell curve around an average. A driver's simulated result is
**resampled from the positions they have actually finished in this
season**, because an average hides the distinction that decides
championships: alternating wins and retirements is a different
proposition from finishing fourth every weekend, and the mean is
identical. Retirements fire at each driver's measured rate.

Every run also **re-draws the driver's own level first**, bootstrapping
their results before playing the season against that version of them.
Twelve races is a small sample, and treating the level as known is how a
projection becomes more certain than anybody should be — on the 2026
season that single change moved the leader from 99.3% to 95.4%.

### A forecast that checks itself

- **`backtest_projection()`.** Replays the model at a point in each past
  season where the answer was not yet known, and scores it. Results are
  bucketed by claimed confidence, because a hit rate off seven seasons
  means nothing while "was 95% actually 95%" means something.
- On 2019-2025 at round 12 it went **5/5 in the 90%+ bucket**; both misses
  were seasons it had itself called at 53% and 57% — the two that ran to
  the final round. A model that knows when it does not know.

### Also

- **`championship_projection(..., as_of=N)`.** Standings as they stood
  after any round, which is what makes the backtest possible and lets a
  title race be replayed from any point in its history.
- **`f1_title_race`** joins the agent catalogue, returning the arithmetic
  and the projection together.
- Note the neighbours: `championship_prediction` (from `feeds`) is F1's own
  live "if it ended now" feed; `championship_projection` is this model.
  One reports, the other forecasts.

## 0.12.0

**The library stops pretending F1 began in 2023, and learns to read a race
lap by lap.**

### Twenty-seven more seasons

- **`archive.py`.** `load_archive(2008, 18)` returns the 2008 Brazilian Grand
  Prix — results, lap-by-lap running order, lead changes, laps led — for the
  seasons the live-timing feeds never covered. Lap times reach back to 1996
  and pit stops to 2011, which is what the historic record actually holds;
  the 2023 boundary was a property of one source, not of the sport.
- **Coverage is stated, not implied.** Every return value carries a `coverage`
  block naming what that era holds. 2008 has no stint data anywhere, so
  `ArchiveRace` has no `stints()` at all rather than an empty dict that reads
  like "nobody pitted". A fabricated stint is worse than a missing one.
- **`jolpica.race_rows`, `lap_timings`, `pit_stops`.** Jolpica's `laps` and
  `pitstops` paginate *inside* a single race, so the generic pager — which
  counts races — walked forever and tripped its own guard. These walk the
  inner list instead.

### How a race unfolded

- **`Race.running_order`.** Who was where at the end of every lap, from the
  only ordering the lap feed actually witnesses. A retirement shortens the
  list rather than freezing a ghost in place.
- **`Race.position_changes`.** Per lap, how much the order churned and who
  made the largest single gain. Laps where the field simply strings out score
  zero, so the peaks are the laps worth watching.
- **`Race.battles`.** Pairs that held consecutive positions within 1.5 s for
  at least three laps, with the closest the gap got. A scrap for eighth that
  ran a third of the race never appears in a classification; it is often the
  best part of the afternoon.

### Seasons against each other

- **`title_margins`.** Championships ranked by how close they finished — in
  points, and relative to what a win was worth that season. Points systems
  changed repeatedly, so a raw margin cannot compare eras: one point in 1958
  was most of a win, and two points today is not.
- **`season_shape`.** Each contender's running total, who led after every
  round, and where the lead changed hands. Two seasons can end on the same
  margin and look nothing alike.

### Undercuts against a real yardstick

- **`circuit_pit_loss`** is now wired into `pit_exchanges`, which had been
  reporting `pit_loss_reference_s: null` while the parser for it already
  existed. Verdicts carry `share_of_pit_loss`, so "gained 2.1 s" is read
  against the ~23 s the stop cost — and the safety-car and VSC figures are
  there for why a neutralised stop is cheap.

### The feed's own passing signals

- **`overtake_signals`, `overtake_hotspots`.** `DriverRaceInfo` publishes an
  `OvertakeState` per car that barely ever changes — about a hundred
  transitions in nineteen thousand records. That sparsity is the value: the
  transitions are a free index of the moments worth looking at, independent
  of any passing logic of our own. Read as "something happened here", not as
  a completed pass.

### Also

- Six new agent tools: `f1_running_order`, `f1_battles`, `f1_archive_race`,
  `f1_closest_titles`, `f1_season_shape`, `f1_highlights` — sixteen in all.
- Two invariants added to `AGENTS.md`: an era's limits are stated and never
  estimated, and lap keys stay integers internally (`jsonsafe` stringifies
  them, and `"10"` sorts before `"2"`).

## 0.11.1

The MCP registry verifies that whoever publishes a listing also owns the
package it points at, by looking for an ownership marker in the README as
PyPI serves it. A published README is immutable, so carrying that marker
takes a release of its own. `tests/test_docs.py` now holds the marker to
the name in `server.json`.

## 0.11.0

**f1verse is now callable by agents, not only by people — and it reaches the
wire it used to read second-hand.**

### Live timing, and lap tables rebuilt from it

- **`sources/liveclient.py`.** The official SignalR live feed over a WebSocket
  written in the standard library. Connecting requires three undocumented
  courtesies — the load balancer's affinity cookie from a pre-flight request,
  the official application's user agent, and an invocation id on the
  subscription — and all three now live in one place. `record` stamps every
  frame with its arrival time, `replay` runs a session back at true speed, and
  `run` survives dropped sockets and session turnover.
- **`sources/timing.py`.** `laps_from_stream` rebuilds per-driver lap tables
  from the raw patch stream, whose arrival order lies. The grace window, the
  credibility ceiling, blank-versus-unknown, and earliest-witness lap ends are
  encoded with their reasons; every lap row carries its provenance.
- **`_clock.py`.** One parser for every wire clock, lap and wall-time shape.

### Strategy and stewards

- **Tyre life.** `stint_degradation`, `circuit_abrasion`, `tyre_outlook` and
  `fuel_normalised`. Rates are fitted to fuel-normalised clean laps only, and a
  stint with too few of them reports that instead of a number fitted to noise.
- **`lap_deletions`.** Every lap time race control struck out, with the reason
  and whether a reinstatement reversed it.
- **`strategy_rollout`** — seeded, reproducible strategy comparisons.
- **`gaps.reconcile`** — a gap series that keeps its provenance.
- **Per-host hourly request budgets** in `http.py`.

### The agent surface

- **MCP server.** `uvx --from f1verse f1verse-mcp` starts a Model Context
  Protocol server over stdio. It is implemented in the standard library
  rather than on the MCP SDK, so the zero-dependency rule holds and the
  process answers `tools/list` in roughly 140 ms.
- **Ten tools**, including `f1_tyre_wear` and `f1_deleted_laps`.
- **Tool catalogue.** `f1verse.tools()` returns MCP-dialect JSON schemas,
  `f1verse.tools("openai")` returns function-calling schemas, and
  `f1verse.call_tool(name, arguments)` executes one. The MCP server serves
  the same catalogue, so the two surfaces cannot drift apart.
- **Errors written to be read by machines.** An unknown tool name lists the
  tools that exist, a missing argument names it, an unexpected argument
  names what is accepted.
- **Documentation site** at <https://jinsim.github.io/f1verse/>, one page per
  question, generated by `scripts/build_docs.py`.
- **`llms.txt` and `llms-full.txt`** so a language model can take in the
  whole library in one fetch.
- **`server.json`** for the Model Context Protocol registry.
- New top-level exports: `stint_degradation`, `circuit_abrasion`,
  `tyre_outlook`, `fuel_normalised`, `lap_deletions`, `strategy_rollout`,
  `reconcile_gaps`.
- Packaging metadata: Beta status, per-version Python classifiers,
  documentation/issues/changelog URLs, `f1verse-mcp` console script.

No behaviour of the existing API changed.

## 0.10.0

Observable corrections and per-session quality: `quality_report`,
`snapshot`/`diff`, the revision journal, and the `Session` base class that
gives every kind of session on a weekend the classification it actually has.

## 0.9.1

Release pipeline hardening.

## 0.9.0

Grounded narration and safer retrieval.
