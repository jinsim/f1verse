# Try f1verse

Run these examples from a checkout with Python 3.9 or newer.

```bash
python -m pip install -e .
```

| I want to… | Start here |
| --- | --- |
| Explore a lap chart offline | [Try the fictional replay](#explore-a-lap-chart-offline) |
| Summarize what happened in a race | [Build a race story](#build-a-race-story) |
| Compare two drivers over a season | [Compare drivers](#compare-drivers) |

## Explore a lap chart offline

```bash
python -m f1verse demo
```

Open `demo.html` in your browser to follow a driver, jump to a lead change
and compare tyre stints. The command generates a fictional race and the HTML
works offline. Use `-o another-demo.html` to write to a different file.

## Build a race story

```bash
python examples/race_story.py
```

[The race story script](race_story.py) fetches the 2026 Dutch Grand Prix,
prints its timeline and top five, and writes `story.json` in the current
directory. Edit the arguments to `f1verse.load(year, round)` to pick another
Grand Prix from 2023 onward.

## Compare drivers

```bash
python examples/compare_drivers.py 2024 max_verstappen "Lando Norris"
```

[The driver comparison script](compare_drivers.py) accepts a season from
1950 onward and two driver IDs, full names or abbreviations. Use an ID if
more than one driver matches. It reports the standings round, championship
positions and points, the points margin, and each driver's Grand Prix wins
in the classified rounds. Shared wins appear for both drivers. Championship
points reflect the source's scoring, including sprint results and adjustments
where applicable.

The two data recipes fetch public source data on first use and use a local
cache for repeat runs.
