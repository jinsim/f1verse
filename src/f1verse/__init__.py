# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 jinsim <https://github.com/jinsim>

"""f1verse — the story layer for Formula 1 data.

>>> import f1verse
>>> race = f1verse.load(2026, 12)
>>> race.laps_led()              # {'ANT': 32, 'NOR': 31, 'HAM': 9}
>>> race.story()                 # whole race as JSON-safe dict
>>> race.crosscheck()            # validate before publishing
>>> race.quality_report()        # completeness, age, corrections, verdict
>>> f1verse.load_session(2026, 12, "Qualifying").segments()
>>> f1verse.tools()              # JSON tool schemas for an LLM/agent

Seasons 2023 onward. Historic records, circuits and careers reach back
to 1950.
"""
from . import http
from ._version import __version__
from ._replay import replay_html

__license__ = "Apache-2.0"
__copyright__ = "Copyright (C) 2026 jinsim"
__source__ = "https://github.com/jinsim/f1verse"
from ._json import jsonsafe
from .archive import ArchiveRace, coverage as era_coverage, load_archive
from .feeds import (championship_prediction, overtake_hotspots,
                    overtake_signals, team_radio, timing_stats)
from .gaps import format_gap, reconcile as reconcile_gaps
from .circuit import (directory as circuit_directory, layout_diagnostics,
                      profile as circuit_profile)
from .crosscheck import crosscheck
from .fia import documents as fia_documents, power_unit_documents
from .history import (career, circuit_history, milestones, season_recap, season_shape,
                      standings, title_margins)
from .session import SCHEMA_VERSION, Practice, Qualifying, Session
from .race import Race, load, load_session, sessions
from .quality import diff, lap_deletions, quality_report, snapshot
from .schedule import due, season, status
from .telemetry import lap_telemetry, lap_trace, top_speeds
from .weather import readings as weather_readings, summary as weather_summary
from .narration import (brief, narrate, prompt as narration_prompt,
                        race_facts, unsupported_numbers, verify)
from .predict import (backtest_projection, championship_projection,
                      grid_base_rates, recent_form, strategy_rollout,
                      title_scenarios, win_probabilities)
from .reference import audit as circuit_audit
from .reference import facts as circuit_facts
from .reference import review as circuit_review
from .reference import stale as circuit_facts_stale
from .strategy import (circuit_abrasion, circuit_pit_loss, fuel_normalised,
                       pit_exchanges,
                       stint_degradation, tyre_outlook)
from .teammates import head_to_head
from ._tools import catalog as tools, call as call_tool
from .events import race_events, turning_points
from .evaluation import forecast_scores
from .reliability import retirement_risk
from .strategy import pace_changes
from .narration import fact_catalog

enable_cache = http.enable_cache
cache_info = http.cache_info
clear_cache = http.clear_cache
revisions = http.revisions
vintage = http.vintage
configure_source = http.configure_source
source_status = http.source_status
__all__ = ["__version__", "__license__", "__source__",
           "configure_source", "source_status", "race_events", "turning_points",
           "pace_changes", "retirement_risk", "forecast_scores", "fact_catalog",
           "load", "load_session", "sessions", "Race", "Session",
           "Qualifying", "Practice", "format_gap", "jsonsafe", "enable_cache",
           "cache_info", "clear_cache", "revisions", "vintage",
           "quality_report", "snapshot", "diff", "SCHEMA_VERSION",
           "season", "status", "due", "season_recap", "replay_html",
           "championship_prediction", "team_radio", "timing_stats",
           "crosscheck", "career", "milestones", "circuit_history", "standings",
           "circuit_profile", "circuit_survey", "circuit_directory",
           "circuit_facts", "circuit_audit", "circuit_review",
           "circuit_facts_stale", "layout_diagnostics", "head_to_head", "win_probabilities",
           "grid_base_rates", "recent_form", "strategy_rollout",
           "title_scenarios", "championship_projection",
           "backtest_projection",
           "pit_exchanges", "stint_degradation", "circuit_abrasion",
           "tyre_outlook", "fuel_normalised", "lap_deletions",
           "reconcile_gaps",
           "fia_documents", "power_unit_documents", "lap_telemetry",
           "lap_trace", "top_speeds", "weather_readings", "weather_summary",
           "race_facts", "brief", "narrate", "narration_prompt", "verify",
           "unsupported_numbers", "tools", "call_tool"]


def circuit_survey(year: int, rnd: int, drivers: int = 6, laps: int = 3):
    """Measure a circuit from the telemetry of one of its races.

    Elevation, the corners as the car experienced them, where overtakes
    happen, how much of the lap is flat out, and the width and camber of
    the road the field used. Imported lazily because it is the one circuit
    call that fetches telemetry.
    """
    from .race import load
    from .survey import survey
    return survey(load(year, rnd), drivers=drivers, laps=laps)
