# Plan: Scenario Generator

Task for the next participant. It describes what to do, what to assemble from, in what format and in what order..
How to raise your surroundings — [SETUP.md](SETUP.md). How does the project work as a whole? — [PROJECT.md](PROJECT.md).

## Goal

Make a generator that collects a rebalancing scenario from the settings:

- **city or synthetic mesh**;
- **points (parking)**: how much, where (of OSM, manually by clicking or list of coordinates), what type;
- **scooters**: how much is it, how much does it cost at each point now and how much is needed by the next period;
- **vans**: how much, capacity, where they start;
- **time**: period of day (morning / afternoon / evening / night), start time, deadline;
- **traffic**: model by road class or off, its own coefficients;
- **weather**: clear / rain / snow / forecast Open-Meteo and slowing down the vans;
- **road closures**: where and at what minute.

The scenario should:

1. saved to a file and opened again (settings + seed → same result);
2. issue **Case JSON format `benchmarks_v2`** — ours decides `planner/bench.py` and checks the official `benchmark.py evaluate`;
3. appear on the website: on the city map (`index.html`) and in the benchmark section (`bench.html`);
4. also work as a generator **your (custom) benchmark**: in this mode, it only takes conditions that affect the score, and the benchmark is clearly marked as custom (see “benchmark mode»);
5. select on the site **a separate selector “scenario”»**, not in the selection of cities (so they decided: only cities are in the header).

## What you already have and what to take

| What | Where | How useful |
|---|---|---|
| Format Case JSON v2, check `validate_case`, evaluator `evaluate`, periods and deadlines `WINDOWS` (morning 180, day 420, evening 300, night 540 min) | `benchmarks_v2/benchmark.py` | target format and verification of each generated scenario |
| Synthetic generator: mesh, `travel_minutes` by periods, target weights by zone types, closures | `benchmarks_v2/generate.py` (`make_case`, `LEVELS`, `TARGET_WEIGHTS`, `TRAFFIC_SPEEDS`) | basis for synthetic mode; someone else's code, **we don't rule**, import or copy ideas |
| Solver: annealing, paths taking into account closures, output Solution JSON | `planner/bench.py` (`solve`, `Problem`, `Net`) | solves the generated Case |
| Assembling a city from OSM: parking by tags, areas, distribution of scooters by type (`CUR_W`, `TGT_W`), van starts, accidents | `mockup/build_city.py` (`candidates`, `pick_zones`, `districts`, `allocate`, `build`) | points and scooters for a real city |
| Road graph, traffic by road classes and slots (`TRAFFIC`, `road_class`, `jam_of`), demo plan, van routes for map | `mockup/build_data.py` (`load_graph`, `nearest`, `plan`, `build`) | graph and travel time for a real city, data for a map |
| Grid weather | `mockup/weather.py` (`for_city`, `city_box`) | forecast mode» |
| Server with API | `server.py` (`/api/bench`, `/api/solve`, `/api/cases`) | add here API generator |
| Website | `mockup/index.html` (`?city=`, `?case=`), `mockup/bench.html` (`?case=`, uploading your JSON) | screenplay screening |

`mockup/cities/<slug>.json` — already assembled cities. Their format is the same as `mockup/data.json` (keys `center`, `start_clock`, `slots`, `plan_slot`, `traffic`, `streets`, `zones`, `nodes`, `vans`, `block`, `metrics`, `city`). weather — `cities/<slug>.weather.json` (`bbox`, `nx`, `ny`, `times`, `hours[t][point] = [type, mm/h, °C, m/s]`).

## scenario settings format (suggestion)

File `scenarios/<id>.json`. Everything that is not specified is taken by default.

```json
{
  "version": 1,
  "id": "kazan_night_rain",
  "mode": "map",
  "name": "Kazan, night, rain, 3 van",
  "seed": 42,

  "city": "kazan",
  "period": "night",
  "start_clock": "23:00",
  "deadline_minutes": 540,

  "zones": {
    "source": "osm",
    "count": 20,
    "min_distance_m": 500,
    "points": [
      { "name": "Kremlin", "lat": 55.7989, "lon": 49.1064, "type": "leisure", "current": 12, "target": 6 }
    ]
  },
  "scooters": { "total": 180, "imbalance": 0.3 },
  "vans": { "count": 3, "capacity": 10, "starts": "spread" },

  "traffic": { "mode": "model", "multipliers": null },
  "weather": { "mode": "preset", "preset": "rain", "slowdown": { "rain": 0.15, "snow": 0.30 } },

  "closures": [ { "at_minute": 40, "street": "Kremlin Dam" } ]
}
```

Fields:

- `city` — slug from `mockup/build_city.py` (`kazan`, `yoshkar-ola`, …) or `null` for synthetic mesh (then `grid: {width, height, step_km}`).
- `zones.source`: `osm` — take from OSM how `build_city.py`; `manual` — only `points`; `mixed` — `points` plus additional from OSM up to `count`.
- `zones.points[].current/target` — if not specified, distribute from `scooters.total` by weights of zone type and period.
- `scooters.imbalance` — share of scooters that need to be transported (0.3 = 30%).
- `vans.starts`: `spread` (the most distant points, as in `build_city.py`), `depot` (one point) or list `[lat, lon]`.
- `traffic.mode`: `model` (odds `TRAFFIC` from `build_data.py`), `off` (everything 1.0), `custom` (their `multipliers[class][period]`).
- `weather.mode`: `clear`, `preset` (`rain` / `snow` for the whole city or in a stripe-front), `forecast` (Open-Meteo on date and hour).
- `closures[]` — by street name, by `edge_ids` or "random on the van's path» (`"random": true`).

benchmark restrictions that must be observed when generating Case: van capacity 10, the van leaves empty (`initial_load: 0`), amount `current` = amount `target` at all stations, everything is achievable according to the graph, the closures are constant.

## How does it turn out from the settings Case JSON

1. **Graph.**
   - Synthetics - mesh, as in `generate.make_case`.
   - City - OSM graph from `build_data.load_graph(place)`. The entire graph of Kazan (~7,8 thousand nodes, ~19 thousand edges) should not be given to the solver: it takes a long time.
   - Recommendation: **compress the graph** — take the shortest paths between all pairs of zones and van starts and leave only the edges that belong to them (their id — real id ribs OSM). Nodes - coordinates in km from the center (`x_km`, `y_km`), like in synthetics.
2. **Travel time.**
   - `travel_minutes[period]` for each edge = length / speed of road class × traffic jam ratio for the period.
   - If the weather is on, multiply by `1 + slowdown`, but only for edges inside the precipitation zone. For forecasting - based on the hour the scenario starts.
   - Important: the evaluator takes time according to the scenario period; he does not change the weather within one run.
3. **Stations** — zones with `current` / `target`; `id` — short (`z01` …), put the name in a separate field.
4. **Vans** — `{"id": "v1", "start_node_id": …, "capacity": 10, "initial_load": 0}`.
5. **Closures** → `events: [{"at_minute": …, "edge_ids": [...]}]`.
6. Check `benchmark.validate_case(case)` and drive away `planner.bench.solve` — the scenario must be solved completely (`complete`).

In parallel, the generator writes data for the card in the format `cities/<slug>.json`. The easiest way is to call `build_data.build(...)` with zones and vans from the scenario. An alternative is to translate the solution Case in map format, as it already does `/api/solve` in `server.py`.

## benchmark mode: your own (custom) benchmark

The same generator collects **our own benchmark**: the solver and the official evaluator check them like scenario from `benchmarks_v2`.

**Mode** set in settings: `"mode": "benchmark"` (only Case for the evaluator) or `"mode": "map"` (Case + map data to display). Default `map`.

**In benchmark mode, the generator only looks at what affects the score.** The evaluator sees the graph, `travel_minutes` by period, stations, vans, closures and deadline. Everything else is discarded, and the generator writes a list of discarded (`"ignored": [...]` in the report and a warning in the console).

| Condition | Affects the benchmark? | What does a generator do? |
|---|---|---|
| points, `current` / `target` | yes | stations |
| vans: number, starts, capacity | yes | `trucks` (benchmark capacity — 10, other value - error) |
| period, term | yes | `period`, `deadline_minutes` |
| traffic | yes | multipliers built into `travel_minutes` by period |
| closures | yes | `events` |
| weather | only if sewn during travel | deceleration in the precipitation zone, built into `travel_minutes` at the start; weather changes during the run, particles, hourly forecast - discarded |
| start time (`start_clock`) | no | discarded (the evaluator counts minutes from zero) |
| scooters separately: charge, numbers, breakdowns, models | no | are discarded, leaving only the quantity at the station |
| districts, names of streets and zones, colors, 3D, substrate | no | are discarded (names can be left for reference in `name`) |

**How to mark that a benchmark is custom** (it is imperative that they cannot be confused with the general course set):

- in Case JSON: `"custom": true`, `"source": "qclaude-scenario-generator"`, `"generator_version": 1`, `"spec_id": <id settings>`, `"seed"`;
- `id` starts with `custom_` (for example `custom_kazan_night_s42`);
- the files are in `scenarios/benchmarks/`, **not** in `benchmarks_v2/cases`;
- the settings from which the benchmark is compiled are saved side by side (`scenarios/benchmarks/<id>.spec.json`), so that it can be rebuilt;
- extra fields (`custom`, `source`, …) `validate_case` passes - checked 02.12, separate `.meta.json` not needed.

**Where can you see them?:**

- `bench.html` — a separate “Custom” group in selecting a scenario and a “custom” box next to the name;
- `GET /api/cases` gives away the field `custom: true`;
- mass run (flag `--cases` already there): `python3 -m planner.bench run --cases scenarios/benchmarks --out results/custom.csv`, summary — `python3 -m planner.bench summary results/custom.csv`;
- **to official tables** (`results/ours.csv`, `docs/benchmark_results.md`, slides “ours against” greedy on course set») **custom ones never arrive**. During the defense we say separately: “on our scenarios».

## Phases

| # | Phase | Done when |
|---|---|---|
| 1 | Settings format + check + synthetic mode + benchmark mode | `python3 -m scenarios.generate scenarios/examples/grid_easy.json -o case.json` gives Case, which passes `validate_case` and is decided `planner.bench` completely; identical seed → same file; with `"mode": "benchmark"` — mark `custom`, `id` s `custom_`, list of discarded conditions |
| 2 | Real city: points (OSM / manual/mixed), scooters, vans, compressed graph, traffic | the scenario for Kazan and Baltasy is being solved completely; `edge_ids` the solution contains real edges OSM; map opens scenario data |
| 3 | Weather and closures in the scenario | rain or snow changes `travel_minutes` in the precipitation zone; the street name closure falls into `events`; the map shows the precipitation zone and closures |
| 4 | API servers + custom benchmark on `bench.html` | `POST /api/scenario` (body - settings) → Case + map data + solution; `GET /api/scenarios` — list of saved; `GET /api/scenario?id=`; `/api/cases` gives away custom s `custom: true`, on `bench.html` — “Custom” group and die |
| 5 | Editor on the site | separate page `scenario.html` or panel: settings form, clicking on the map adds a point, quantity sliders, selection of period, weather and traffic jams, “Generate” button → open in `index.html` and `bench.html`; select “Scenario” separately from select cities |
| 6 | Tests and documentation | `scenarios/test_generate.py`: format checking, scooter sum, determinism by seed, solvability; section in `PROJECT.md` and `mockup/README.md` |

Phases 1–4 do not depend on the interface, they can be checked from the console.

## Where to put the code

```
scenarios/
  __init__.py
  spec.py            # settings format: default values, check
  generate.py        # settings → Case JSON (+ map data); CLI
  graph.py           # graph compression OSM to the paths between zones
  test_generate.py
  benchmarks/        # custom benchmark: custom_<...>.json + .spec.json (in the repo)
  examples/          # ready settings: grid_easy.json, kazan_night_rain.json, baltasi_morning.json
  saved/             # saved from the editor (in .gitignore or in the repo - solve)
mockup/scenario.html # editor (phase 5)
```

## Rules that must not be broken

- **Don't touch the benchmark:** `benchmarks_v2/` — The general code of the course, its files are not edited. Scenarios and custom benchmark - separate from `benchmarks_v2/cases`; they are not included in the official tables and reports.
- **Custom - always checked:** `custom: true` and `id` s `custom_`. The generator does not write the file without a mark.
- **Page scale:** no more 500 scooters on the map, otherwise it slows down (as the user requested).
- **Separate selectors:** in the header of the map there are only cities; scenarios - your select.
- **Determinism:** the whole case through `random.Random(seed)`, without `random.random()` globally.
- **External services** (Overpass, Nominatim, Open-Meteo) — only during assembly, with cache; there are no requests for them on the site at the time of display.
- Overpass answers 413 for detailed city boundaries - requests for a simplified boundary (see. `area()` in `build_city.py`).

## Open questions (resolve at the beginning of the phase 1)

- Saved scenario from the editor - commit to the repo or keep locally?
- Weather inside the run: the benchmark evaluator does not know how to change the time along the way. Leave “weather at start” or add time change only for display on the map?
- Do you need synthetics on the site, or an editor only for real cities??
