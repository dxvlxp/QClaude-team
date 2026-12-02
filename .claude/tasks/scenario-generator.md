# Scenario generator

## Goal
Generator of rebalancing scenarios from settings: points, scooters, vans, period and time, traffic, weather, closures.
He's a generator **your (custom) benchmark**: in mode `benchmark` takes only conditions that influence the assessment (graph, time by period, stations, vans, closures, deadline), discards the rest and reports; the benchmark is marked `custom: true`, `id` s `custom_`, lies in `scenarios/benchmarks/`, not included in official tables.
Output — Case JSON format `benchmarks_v2` (decides `planner/bench.py`, checks `benchmark.py evaluate`) and data for the card; on the site there is a separate “scenario” selector and an editor.
Full plan, format of settings and what to get from where: **[docs/SCENARIO_GENERATOR.md](../../docs/SCENARIO_GENERATOR.md)**. Environment: [docs/SETUP.md](../../docs/SETUP.md).

## Phases
| # | Phase | Status |
|---|---|---|
| 1 | Settings format + check + synthetic mode + benchmark mode (CLI) | ⏳ |
| 2 | Real city: points, scooters, vans, compressed graph OSM, traffic | ⏳ |
| 3 | Weather and closures in the scenario | ⏳ |
| 4 | API servers (`/api/scenario`, `/api/scenarios`) + custom on `bench.html` | ⏳ |
| 5 | Editor on the website + “Scenario” selector separately from cities | ⏳ |
| 6 | Tests and documentation | ⏳ |

## Solutions
- 02.12 — We leave the task to the next participant; plan and format - in `docs/SCENARIO_GENERATOR.md`.
- 02.12 — the map header contains only cities; scenarios - separate select (user request).
- 02.12 — `benchmarks_v2/` we don't rule; generator scenario live separately (`scenarios/`).
- 02.12 — we compress the graph of a real city to the shortest paths between zones so that the solver can keep up.
- 02.12 — the generator also makes its own benchmark (user request): only influencing conditions, mandatory mark “custom”, separately from the course set and its tables.

## Current Status
Generator and API made by a member (thread feature/scenario-generator, merged into claude-plan 435743d): `scenarios/generate.py`, `/api/scenario(s)`, simple `scenario.html`, custom benchmark in `scenarios/benchmarks/`. Continued (editor on map) — **`.claude/tasks/scenario-editor.md`**.
Initially it was: the code has not been started. There is everything to rely on: `benchmarks_v2/generate.py`, `mockup/build_city.py`, `mockup/build_data.py`, `mockup/weather.py`, `planner/bench.py`, `server.py`.

## Next step
Phase 1: solve open questions from the end of the plan, create `scenarios/spec.py` and `scenarios/generate.py`, example `scenarios/examples/grid_easy.json`.
