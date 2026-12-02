# QClaude — Electric Scooter Rebalancing

QClaude plans how vans should move electric scooters from surplus zones to zones with unmet demand. It minimizes total fleet distance while respecting capacity and delivery deadlines, and recalculates remaining routes when a road closes during a trip.

Built for the **Introduction to Artificial Intelligence hackathon at Innopolis University**, the project combines a Python optimization engine, a reproducible benchmark, and an interactive city simulation.

## Features

- Assign pickup and delivery quantities and order each van's stops.
- Improve a greedy baseline with simulated annealing, multiple restarts, and ruin-and-recreate moves.
- Output explicit road paths that account for closure times.
- Close a road during playback and reroute vans from their current state.
- Explore six cities, time-of-day traffic, routes, and scooter distribution.
- Create seeded grid or city scenarios with configurable demand, weather, and closures.
- Compare our solver with the shared greedy baseline using the course evaluator.

## Quick start

You need **Python 3.10 or newer** and Git. The solver, local server, grid scenario generator, and benchmark use only the Python standard library.

```bash
git clone https://github.com/dxvlxp/QClaude-team.git
cd QClaude-team
python server.py
```

On systems where Python is named `python3`, use that command instead. Open:

| Page | Address | What to try |
|---|---|---|
| City map | http://localhost:8765/ | Play a route, change the time of day, or click a street to close it. |
| Benchmark | http://localhost:8765/bench.html | Select a case, compare plans, and close a road during playback. |
| Scenario editor | http://localhost:8765/scenario.html | Generate and validate a custom scenario. |
| Design showcase | http://localhost:8765/design/ | Browse components, themes, map markers, and slide templates. |

Use `python server.py --port 9000` to choose another port. The server binds to `127.0.0.1`. City maps need internet access for map tiles and browser libraries; the benchmark page uses no external libraries. Prebuilt city data is included.

## How it works

1. **Model the task.** A case defines a directed road graph, station stocks and targets, van starting positions and capacities, a deadline, traffic weights, and closures.
2. **Build a baseline.** Start with the shared greedy pickup-and-delivery plan.
3. **Improve the plan.** Simulated annealing changes stop sequences and moves feasible work between vans. Four restarts explore alternative plans; larger cases also use ruin-and-recreate moves.
4. **Route and validate.** Attach explicit `edge_ids` to each leg, accounting for closure times. Replay candidates with the official evaluator and keep the best complete solution, retaining greedy as a fallback.
5. **Respond to new closures.** Preserve completed work and onboard cargo, finish any road segment already entered, and recalculate the remaining journey.

The main objective is **total distance**. Makespan—the time when the final van finishes—is a secondary criterion. The solver is a heuristic and does not establish global optimality. See [the algorithm guide](docs/ALGORITHM.md) for move definitions, constraints, and routing details.

## Benchmark results

The committed report covers **1,000 course scenarios**: 331 easy, 330 medium, 330 hard, and 9 control cases. Both methods completed all 1,000 cases. With explicit road paths, QClaude used less distance in **992 cases**, tied in **8**, and was worse in **0**.

| Difficulty | Cases | Greedy distance, km | QClaude distance, km | Distance reduction |
|---|---:|---:|---:|---:|
| Easy | 331 | 18.39 | 8.24 | 55.2% |
| Medium | 330 | 71.80 | 21.57 | 70.0% |
| Hard | 330 | 216.46 | 48.60 | 77.5% |
| Control | 9 | 2.96 | 2.80 | 5.4% |

Distances are averages from the recorded **explicit `edge_ids` evaluation**. Evaluations that omit `edge_ids` use the evaluator's router and are reported separately. These are recorded results, not a fresh run on your machine. See [the full report](docs/benchmark_results.md) and [comparison rules](docs/uniform_rules_for_everyone.txt).

### Solve and evaluate one case

Run commands from the repository root:

```bash
python -m planner.bench solve benchmarks_v2/cases/hard_daytime_s100.json -o solution.json
python benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/hard_daytime_s100.json solution.json
```

The solver also writes a companion reroute log for the visualizer. Give the evaluator the solution JSON, rather than the reroute log.

### Run the full suite

```bash
python -m planner.bench run --out results/ours.csv --solutions results/solutions_ours
python -m planner.bench summary results/ours.csv
```

Use `--workers N` to control parallelism or `--limit N` for a smaller run. To evaluate generated cases, pass `--cases scenarios/benchmarks` and save their results separately, for example to `results/custom.csv`.

## Tests

```bash
python -m unittest planner.test_planner planner.test_bench scenarios.test_generate
python -m unittest discover -s benchmarks_v2 -p "test_*.py" -v
```

Live replanning tests use pytest:

```bash
python -m pip install pytest
python -m pytest planner/test_live.py -q
```

## Project structure

| Path | Purpose |
|---|---|
| `server.py` | Local server and solve, scenario, and replanning APIs. |
| `planner/` | Benchmark solver, live replanning, original routing library, and tests. |
| `scenarios/` | Scenario generator, specifications, custom cases, and tests. |
| `mockup/` | Map, benchmark UI, scenario editor, prebuilt city data, and data builders. |
| `mockup/design/` | Design tokens, icons, components, and slide examples. |
| `benchmarks_v2/` | Shared course evaluator, baseline, and 1,000 input cases. |
| `visualizer/` | Shared course solution visualizer. |
| `results/` | Recorded benchmark results. |
| `docs/` | Setup, architecture, algorithms, rules, and results. |

## Optional: rebuild city data

Rebuilding OpenStreetMap data requires additional geospatial packages. It is unnecessary for running the bundled demo or course benchmark.

```bash
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` in Windows PowerShell, or `source .venv/bin/activate` on macOS/Linux. Then run:

```bash
python -m pip install osmnx==2.2.0
python mockup/build_city.py kazan
python mockup/weather.py kazan
```

Available city slugs: `kazan`, `yoshkar-ola`, `nizhnekamsk`, `almetyevsk`, `elabuga`, and `baltasi`. Use `all` to rebuild every city. See [setup](docs/SETUP.md) and [the map guide](mockup/README.md).

## Limitations

- Live replanning retains each van's assigned stops and quantities; it does not transfer remaining work between vans.
- A closure that makes a required station unreachable can prevent replanning.
- Traffic and weather are modeled inputs or cached snapshots, rather than a live traffic feed.
- Larger city demos can exceed course scenario limits; the default `kazan-night` preset uses 180 scooters and 4 vans.
- The older 500-scooter Kazan demo uses an illustrative plan and is labeled accordingly in the interface.

## Documentation

- [Project overview and architecture](docs/PROJECT.md)
- [Setup and troubleshooting](docs/SETUP.md)
- [Optimization algorithm](docs/ALGORITHM.md)
- [Benchmark results](docs/benchmark_results.md)
- [Scenario generator](scenarios/README.md) and [design notes](docs/SCENARIO_GENERATOR.md)
- [Planner reference](planner/README.md)
- [Design system](mockup/design/DESIGN.md)
- [Hackathon requirements](HACKATHON.md)

## Team

| Name | Email |
|---|---|
| Alina Petrova | [al.petrova@innopolis.university](mailto:al.petrova@innopolis.university) |
| Bulat Shaikhutdinov | [b.shaikhutdinov@innopolis.university](mailto:b.shaikhutdinov@innopolis.university) |
| Svetlana Levagina | [s.levagina@innopolis.university](mailto:s.levagina@innopolis.university) |
| Timur Iusupov | [t.iusupov@innopolis.university](mailto:t.iusupov@innopolis.university) |
| David Laptev | [d.laptev@innopolis.ru](mailto:d.laptev@innopolis.ru) |

## Data and acknowledgments

Street and parking data comes from [OpenStreetMap](https://www.openstreetmap.org/copyright), weather forecasts from [Open-Meteo](https://open-meteo.com/), and the map UI uses deck.gl and MapLibre GL. The benchmark evaluator and visualizer were supplied by the course and are credited separately from our planner. See [the project overview](docs/PROJECT.md) for the full dependency and attribution list.
