# QClaude — rebalancing of electric scooters in Kazan

Complete documentation of the project: the task, how to launch it, what it consists of, what algorithms, libraries, services and other people’s developments are used, what has been tested and what has not been done.
Connecting and setting up your environment step by step — [SETUP.md](SETUP.md). Plan the next task (generator of scenarios and custom benchmark) — [SCENARIO_GENERATOR.md](SCENARIO_GENERATOR.md).
Status on 02.12.2026.

## Contents

1. [Task](#1-task)
2. [Quick start](#2-quick-start)
3. [Repository structure](#3-repository-structure)
4. [How everything is connected](#4-how-everything-is-connected)
5. [Algorithms](#5-algorithms)
6. [benchmark and results](#6-benchmark-and-results)
7. [Website](#7-website)
8. [Libraries, services and data](#8-libraries-services-and-data)
9. [Third-party functionality (for the presentation)](#9-third-party-functionality-for-the-presentation)
10. [Tests and verification](#10-tests-and-verification)
11. [Assumptions and Limitations](#11-assumptions-and-limitations)
12. [Development Tools](#12-development-tools)
13. [What's next](#13-whats-next)

---

## 1. Task

Hackathon course Intro to AI (Innopolis). By the next period of the day (morning / afternoon / evening / night), scooters need to be transported from areas with excess to areas with shortage. Vans 2–5, each one accommodates 10 scooters and leaves empty. Scooters in the city 150–200.

The prototype should:

1. assign vans stops and number of scooters (loading/unloading), eliminate all shortages on time, maintain capacity and **minimize total distance**;
2. for each van, select the order of zones and the path along the roads between stops, taking into account traffic jams;
3. simulate road closures during a trip and recalculate the remaining route.

Metrics for presentation: **makespan** (when the last van finishes) and **total distance**.

Sources: [HACKATHON.md](../HACKATHON.md) (hackathon requirements), [Week 14 Lecture Slides.pdf](../Week%2014%20Lecture%20Slides.pdf) (slides 15–25), comparison rules — [uniform_rules_for_everyone.txt](uniform_rules_for_everyone.txt).

Deadlines: 03.12 up to 08:50 — `TeamName.pdf` in Moodle with reference to GitLab; 03.12 s 11:00 — in-person presentation (10 minutes + 5 to questions).

---

## 2. Quick start

Needed **Python 3.10+** (tested for 3.13) and Internet for map tiles and libraries with CDN. No third-party packages are needed for the solver and server.

```bash
python3 server.py
```

- http://localhost:8765/bench.html — section **benchmark**
- http://localhost:8765 — section **Kazan map**

Solve one scenario from the console:

```bash
python3 -m planner.bench solve benchmarks_v2/cases/hard_daytime_s100.json -o sol.json
```

Check the solution with an official evaluator:

```bash
python3 benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/hard_daytime_s100.json sol.json
```

Run all scenarios (8 processes, ~15 minutes) and display tables:

```bash
python3 -m planner.bench run --out results/ours.csv --solutions results/solutions_ours
```

```bash
python3 -m planner.bench summary results/ours.csv
```

Re-compile Kazan map data (need `.venv` s OSMnx, cm. [§8](#8-libraries-services-and-data)):

```bash
.venv/bin/python mockup/build_data.py
```

```bash
python3 mockup/weather.py
```

---

## 3. Repository structure

| Path | What is this | Author |
|---|---|---|
| `server.py` | local server: distributes `mockup/`, solves scenarios, gives API | our team |
| `planner/bench.py` | **benchmark solver**: annealing + paths taking into account closures time, delivery Solution JSON, mass run, summary | our team |
| `planner/test_bench.py` | solver tests (control scenarios, gains from greedy, closures) | our team |
| `planner/routing.py`, `optimizer.py`, `replan.py`, `demo.py`, `test_planner.py` | scheduler library: A*, greedy distribution, SA, re-planning after closures, demo | participant LLIuLLIyJIuku |
| `planner/README.md` | description of the scheduler.) | LLIuLLIyJIuku + section about `bench.py` |
| `mockup/bench.html` | website: section **benchmark** | our team |
| `mockup/index.html` | website: section **Kazan map** (entire interactive layout) | our team |
| `mockup/build_data.py` | builds `data.json`: graph of Kazan streets from OSM, 20 zones, 5 vans, traffic, demo plan and accidents | our team |
| `mockup/data.json` | ready-made map data (to view without Python-dependencies) | generated |
| `mockup/build_city.py` | map data for the city: parking zones and areas from OSM, scooters, vans → `mockup/cities/<city>.json` | our team |
| `mockup/cities/` | collected cities and list for selection (`index.json`) | generated |
| `mockup/design/` | design system for presentation: `tokens.json`, `tokens.css`, `icons.js`, `DESIGN.md` (for AI), showcase `index.html` with components and 6 slide layouts → http://localhost:8765/design/ | our team |
| `mockup/weather.py`, `weather.json` | hourly grid forecast 7×5 points over Kazan | our team |
| `mockup/README.md` | description of the site and layout | our team |
| `benchmarks_v2/` | **general course benchmark**: 1000 scenarios, evaluator, greedy, generator, standards | another team (general benchmark) |
| `visualizer/vizualizator.html`, `VIZUALIZATOR_GUIDE.md` | general solution visualizer | another team |
| `docs/uniform_rules_for_everyone.txt` | uniform rules for comparing results | general course document |
| `docs/benchmark_results.md` | our results tables for the entire set | generated from run |
| `docs/PROJECT.md` | this document | |
| `docs/SETUP.md` | how to connect and run: installation, data collection, services, common problems | |
| `docs/SCENARIO_GENERATOR.md` | plan for a scenario generator and your own (custom) benchmark - for the next participant | |
| `results/` | `ours.csv` and `summary.md` runs (in the repo, they are read by "The whole set" on `bench.html`); 1000 Solution JSON and log - in `.gitignore` | generated |
| `.claude/tasks/*.md` | work plans: `scooter-rebalancing.md`, `cities.md`, `scenario-generator.md` | |
| `.claude/launch.json` | launching the server for preview in Claude Code | |

---

## 4. How everything is connected

```
                Case JSON (benchmarks_v2/cases or your file)
                                  │
                                  ▼
  planner/bench.py ── solve(): greedy benchmark → annealing ×4 (+ ruin & recreate) → ways with edge_ids
                                  │
                                  ▼
  benchmarks_v2/benchmark.py ── evaluate(): official verification of each option,
                                  │          remains the best (never worse greedy)
                 ┌────────────────┼──────────────────────────┐
                 ▼                ▼                          ▼
        Solution JSON     server.py /api/bench        server.py /api/solve
   (for visualizer     → mockup/bench.html         → mockup/index.html?case=<id>
      and evaluator) section “benchmark” scenario on top of Kazan

  mockup/build_data.py (OSMnx) ── data.json ──┐
  mockup/weather.py (Open-Meteo) ── weather.json ──┴──► mockup/index.html  section “Map of Kazan”»
  mockup/build_scenarios.py ── cities/scenarios/<id>.json (+ .case.json) ──┘  presets, solved bench.py

  Closures during a trip (click on the page or map):
  plan + minute + road ─► planner/live.py replan() ─► new plan from now on ─► evaluate()
                             (/api/replan — benchmark, /api/replan-map — map)
```

API servers (`server.py`, standard library only Python, listens 127.0.0.1):

| Request | Answer |
|---|---|
| `GET /api/cases` | list of scenario from `benchmarks_v2/cases` with difficulty level |
| `GET /api/bench?case=<id>` / `POST /api/bench` (body — Case JSON) | scenario, coordinates of nodes, loss of our solution by the evaluator (routes, passages, stops), metrics greedy, Solution JSON |
| `GET /api/summary` | total for the entire set of `results/ours.csv` |
| `GET /api/solve?case=<id>` / `POST /api/solve` | the same solution translated into format `data.json` for Kazan map |
| `POST /api/replan` `{case_id \| case, solution?, minute, edge_ids}` | closures during the trip: new plan from the minute `minute`, loss by evaluator, before/after metrics, log ⟳ |
| `POST /api/replan-map` `{source: {kind, id}, closures: [{minute, street}], period?}` | the same for the city map: all closures in turn from the original plan (or from the plan for a different time of day `period`), answer - map data and log |

Scenario solutions from the set are cached in server memory (64 the latter). Body POST — up to 8 MB.

---

## 5. Algorithms

All algorithms are from the course Intro to AI: finding ways (Dijkstra / A*), greedy heuristics, simulated annealing (simulated annealing). **Full description step by step — [ALGORITHM.md](ALGORITHM.md).**

### 5.1. benchmark solver — `planner/bench.py`

Works directly in benchmark units: km and minutes, loading time 0.

**Solution Presentation.** For each van - the sequence of stops `(station, q)`, where `q > 0` — pick up, `q < 0` — unload. There are no “from → where” pairs: annealing itself decides which sources supply which destinations, combines smaller trips into loads of up to 10 scooters and alternates between loading and unloading. Adjacent stops at the same station merge. Acceptability: loading at every step from 0 up to 10, at the end 0. They pick up only at stations with a surplus, unload only at stations with a deficit, so the station’s flow does not go into the minus in any order.

**Steps:**

1. **Start** — greedy solution from `benchmarks_v2/benchmark.py` (the set is always full).
2. **Annealing**, moves:
   - transfer, exchange, reversal of a segment within a route;
   - transferring a segment with a zero load total (an entire trip) to another van or to another location;
   - exchange of such segments between vans;
   - transferring some scooters between visits to one station;
   - splitting the visit into two;
   - transferring part of the “pick up → unload” pair to another van;
   - **ruin & recreate** (on medium and hard, 2% moves): around 1–4 remove entire trips from neighboring stations (from empty van to empty) or only “pick up → drop off” pairs that concern them; re-pair the loads and unloads by distance and insert each pair into the cheapest allowable space on any van. This is a move within annealing (large neighborhood), not a separate algorithm.

   Cost: total km according to the graph **after all the closures** (this is the upper estimate of the actual distance) + `1e-4 × makespan` (only resolves draws) + penalty 100 km per minute late. The temperature drops geometrically from 2,0 up to 0,02 km. Iterations: easy 30 000, medium 150 000, hard 250 000; **4 restart** with different seed. The shortest routes are calculated only from stations and van starts (`Net(case, sources=…)`), Therefore, the solver can cope with a city graph of several thousand nodes.
3. **Ways with `edge_ids`** (`Net.leg`). For each section, the shortest one is found **by km** a path on which each road is entered strictly before its minute of closure. Search - by tags “km, time of arrival” with discarding dominated tags; this is accurate, because the closures are permanent. After the last closures, a pre-calculated path along the final graph is taken.
4. **Choice.** Each of 4 options are lost to the official `evaluate`. The best one remains in order: complete → km → makespan. Greedy (with his own paths turned into `edge_ids`) — lower bound, so the result is never worse greedy.

Why are the routes by km, and not by time: the purpose of the technical specification is distance, and the period is with a large margin (no less 180 minutes at makespan about an hour). evaluator without `edge_ids` chooses the fastest path, so the second table has a little more km.

### 5.2. Scheduler library — `planner/` (LLIuLLIyJIuku)

- `routing.py` — `Router`: A* by time with the heuristic “Euclidean distance × minimum seconds per unit length», Dijkstra for checking, prohibition of closuresped edges.
- `optimizer.py` — `greedy` (distribution of transportation by vans), `evaluate` (meters and makespan), `optimize` — SA, rearranging entire shipments.
- `replan.py` — `replan_remaining`: recalculation of the remaining plan after closures.
- `demo.py` — offline example (greedy 19,25 km → SA 16,73 km) and an option on the Kazan graph (`--kazan`).

Units are meters and seconds, `service = 90` s. It is not directly used for the benchmark (it has its own units and semantics of closures), but it is the basis for live replanning on defense.

### 5.3. Plans on the city map

- **Presets** (`mockup/build_scenarios.py`) are decided by our `bench.solve` on the city street graph. Kazan preset by default — `kazan-night` «Night rebalancing · 180 scooters, 4 vans»: 20 real zones from OSM, 180 scooters, 103 transport, undergoing course verification (`validate_case`). Preset graph - shortest paths between stations **plus a second path that bypasses the first**, so that the closures always has a detour. Next to the map is `<id>.case.json`: Case and our plans for everything 4 time of day (night 173,3 km / 163 min, morning 185,1 / 138, day 173,3 / 204, evening 183,3 / 243). Rebuild one preset: `python3 -B -m mockup.build_scenarios kazan-night`.
- **Editor scenario** are solved by the same solver when saving (editor limits — `scenarios.limits_for`).
- **Illustrative demo** (`mockup/build_data.py`, `cities/<city>.json`) — mock greedy plan on Dijkstra from networkx, 500 scooters, 8 vans. Left as a scale display, listed signed «mock plan».

### 5.4. Rearrangement during the trip — `planner/live.py`

`replan(case, solution, minute, edge_ids)` — the road closes in a minute `minute`, when the vans are already moving:

1. The current plan is losing to the official `evaluate`; For each van, the state at this minute is taken: what stops have been made, how many scooters are in the back, where it is. A van in the middle of the road reaches the end (you can't turn around).
2. The closures is added to Case event at this moment (past closures remain).
3. What has been done does not change. For the remaining stops, a shorter order is sought (permutations taking into account capacity), for each section there is a new shortest route in km, entering the road only before it is closed (`Net.leg`). Two options are being built (new order and old), the best one remains.
4. The glued plan (up to a minute - as it was, after - new) is checked by the official `evaluate` on Case with new closures. Answer: new Case and solution, before/after metrics, log ⟳ for visualizer.

If the slab is the only access to the zone, the plan does not change, the answer explains why. On hard-scenarios recount ~15 MS, on graph Kazan ~0,3 s.

---

## 6. benchmark and results

**scenario Format** (`benchmarks_v2`, version 2): nodes `{id, x_km, y_km}` (control scenarios have no coordinates), directed roads `{id, from, to, distance_km, travel_minutes{morning, daytime, evening, night}}`, stations `{id, node_id, kind, available, target}`, vans `{id, start_node_id, capacity: 10, initial_load: 0}`, closures `{at_minute, edge_ids}`, `period`, `deadline_minutes`.

**Solution Format**: strictly `{"routes": [{"truck_id", "stops": [{"station_id", "pickup", "drop", "edge_ids"}]}]}`. At the stop, first unloading, then loading. Details — [VIZUALIZATOR_GUIDE.md](../visualizer/VIZUALIZATOR_GUIDE.md).

**Set**: 1000 scenarios — 331 easy (8 nodes, 2 van), 330 medium (24 node, 3 van), 330 hard (64 node, 5 vans), 9 control `edge_*`. Closures in minutes 1–7.

**Comparison rules** ([uniform_rules_for_everyone.txt](uniform_rules_for_everyone.txt)): main table - with explicit `edge_ids`, separate signed - without them (the evaluator chooses the path); do not mix tables; first complete, then `distance_km` and `makespan_minutes`.

**Results** (averages for complete solutions, details — [benchmark_results.md](benchmark_results.md)):

| Difficulty | complete | greedy, km | ours, km | Δ | greedy, min | ours, min |
|---|---|---|---|---|---|---|
| easy | 331/331 | 18,39 | **8,24** | −55% | 25,0 | **15,1** |
| medium | 330/330 | 71,80 | **21,57** | −70% | 61,8 | **32,6** |
| hard | 330/330 | 216,46 | **48,60** | −78% | 112,1 | **62,6** |
| control | 9/9 | 2,96 | **2,80** | −5% | 5,3 | 5,8 |

By scenario: shorter than greedy in **992**, equals in 8, longer — **0** from 1000. Solution time for one scenario (8 processes in parallel, median): easy ~0,4 s, medium ~4,2 s, hard ~11,6 s.

Formulation for slides (according to the rules): greedy — basic heuristics; comparison shows improvement relative to it, but does not prove optimality.

---

## 7. Website

### Section "benchmark"» — `mockup/bench.html`

Just what you need for the benchmark:

- select a scenario from a set or upload your own Case JSON; address `bench.html?case=<id>`;
- input data: graph, stations, how much to transport, vans, closures, deadline;
- ours against greedy according to the evaluator's metrics (complete, distance, makespan, van time, under-delivery, lane changes), button **Solution JSON ↓**;
- graph diagram in km: stations “now/target” (color - excess / deficit / norm), van routes, closures with a minute; time slider and playback;
- route sheets: order of stops, pick up/unload, arrival, time and km of the section, loading, route `edge_ids`; hovering highlights an area on the diagram;
- total for the entire set: both tables and the score “shorter / equal / longer greedy»;
- **distribution plan**: van → zones in order from +picked up/−unloaded, totals, km, end time;
- **closures during trip**: pause at any minute, click on the road on the map - it closes from that minute, the vans are rescheduled (`/api/replan`), on the diagram there is a detour and ⟳; card «Live re-planning»: «according to plan → now” (km, makespan), log for each closures, reset, unload Case + Solution + log ⟳ for `vizualizator.html`. Closures can be added one by one.

No third party libraries: pure HTML, CSS, JS and SVG.

### Section “Map of Kazan”» — `mockup/index.html`

Interactive layout on top of a real city:

- Kazan by default opens a scenario within the technical specifications, solved by our algorithm (`kazan-night`: 180 scooters, 20 zones, 4 vans); on the list «City scenario» — other presets, editor scenario and «Illustrative demo · 500 scooters (mock plan)»;
- **click on the street** during playback closes this block from the current minute: vans are re-planned (`/api/replan-map`), detour on the map, toast with the result and Undo, log entry and “Incidents”, distance tiles and makespan are updated;
- **morning/afternoon/evening/night switch»** on the scenario of our solver, the plan is solved anew with the travel times of this period (for presets, the plans are calculated in advance, the editor’s scenario is calculated on the fly); closures made by clicking are saved;
- select a city in the header (`?city=<slug>`): Kazan (illustrative demo — 500 scooters, 59 parking zones from OSM by 7 districts, 8 vans), Yoshkar-Ola (170 / 22 / 4), Nizhnekamsk (150 / 20 / 3), Almetyevsk (110 / 15 / 3), Yelabuga (70 / 10 / 2), Baltasi (30 / 5 / 2); each has its own graph of roads, parking, accidents and weather forecast;
- plan player above; bottom panel: 2D / 3D, diagram / satellite, theme, street graph, zoom in / out, compass, text scale;
- street graph of all Kazan (7804 node, 19 103 edges from OSM), vans with animation, event log, toast and detour in case of an accident;
- each scooter is a separate point near the zone: number, charge (icon color), signal age, breakdowns, model, distance; scooters move to and from the van;
- switches: 2D / 3D (tilt and volumetric buildings), diagram / satellite, light / dark theme, graph layer;
- a layer of traffic jams for the slots “morning / afternoon / evening / night” (in the scenarios of our solver, the slot also recalculates the plan);
- weather by zones: grid forecast, demo rain and snow fronts, precipitation particles;
- right panel: areas → zones → scooters, vans with cargo, incidents, log; camera flight to the object, tracking the van;
- the page state is saved in `localStorage` (reset — `?reset`);
- `index.html?case=<id>` shows the benchmark scenario on top of Kazan.

Interface in style iOS «Liquid Glass», icons - your own SVG.

---

## 8. Libraries, services and data

### Python — solver, server, tests

Standard library only: `heapq`, `multiprocessing`, `http.server`, `csv`, `json`, `random`, `math`, `unittest`, `argparse`, `urllib`. No need to install anything.

### Python — map data collection (`.venv`, Python 3.12)

| Package | Version | Why |
|---|---|---|
| OSMnx | 2.2.0 | graph of roads of Kazan from OpenStreetMap, speeds and travel times |
| NetworkX | 3.7 | graph and Dijkstra in demo plan |
| GeoPandas | 1.2.0 | addiction OSMnx |
| Shapely | 2.2.0 | street geometry |
| pyproj | 3.8.0 | coordinate projections |
| pandas | 3.1.2 | addiction OSMnx |
| NumPy | 2.5.5 | addiction OSMnx |
| requests | 2.34.2 | addiction OSMnx |

Installation: `python3 -m venv .venv && .venv/bin/pip install osmnx`. Cache OSM — `mockup/.cache` (in `.gitignore`). `weather.py` uses only the standard library.

### Frontend (connects with CDN unpkg, no assembly)

| Library | Version | Where | Why |
|---|---|---|---|
| deck.gl | 9.1.4 | `index.html` | map layers: streets, traffic, routes (TripsLayer), zones, scooters, icons, captions, weather raster |
| MapLibre GL JS | 4.7.1 | `index.html` | vector background, camera, 3D-buildings |

`bench.html` and `vizualizator.html` — no external libraries.

### External services and data

| Service | Why | Where |
|---|---|---|
| OpenStreetMap (through OSMnx / Overpass) | road graph of Kazan | `build_data.py`, once during assembly |
| Open-Meteo | hourly forecast for 3 days to 35 points (7×5) | `weather.py`, once during assembly |
| CARTO Basemaps (Positron, Dark Matter) | light and dark background | `index.html` |
| OpenFreeMap | caption fonts, vector buildings for 3D | `index.html` |
| Esri World Imagery | satellite substrate | `index.html` |

Map data © contributors to OpenStreetMap; substrates © CARTO, OpenFreeMap, Esri. Keys API not needed.

---

## 9. Third-party functionality (for the presentation)

According to the technical specifications, on a separate slide you need to indicate what was taken from other teams:

- **benchmarks_v2** — general course benchmark: scenarios, evaluator `evaluate`, basic `greedy`, generator, reference answers. We use an evaluator to check all decisions and greedy both start and lower bound. Author to specify.
- **vizualizator.html** and **VIZUALIZATOR_GUIDE.md** — general solution visualizer. Our Solution JSON are loaded into it, and the rebuild log `<solution>.reroutes.json` (writes `planner/bench.py`) includes icons ⟳. Author to specify.
- **uniform_rules_for_everyone.txt** — uniform rules of comparison.

Inside the team: library `planner/` (A*, greedy, SA, replanning) - participant LLIuLLIyJIuku; first commits of the repository (README, slides) — david.

---

## 10. Tests and verification

```bash
python3 -m pytest planner/ scenarios/ -q
```

```bash
cd benchmarks_v2 && python3 -m unittest test_benchmark
```

What's checked 02.12:

- tests of the scheduler, solver, replanning and scenario generator: 23 passed (`pytest planner/ scenarios/`), benchmark tests — OK;
- replanning: 37 from 40 random medium/hard with the blockage in the van's path passed completely (3 — test error: minute ≈ 0), 12/12 blocking of van paths in `kazan-night`;
- everything 1000 saved solutions are run through `benchmark.py evaluate` from the console, each as a separate process: 1000 complete, all stops have obvious `edge_ids`;
- in the browser: both sections of the site, scenario from the set, uploading your file, transitions between sections - no errors in the console.

---

## 11. Assumptions and Limitations

- **traffic on the map** influence the plan on our solver scenarios (presets, editor scenarios): the “morning / afternoon / evening / night” slot solves the plan again. In the illustrative demo the slot only recolors the layer. **weather** changes travel time only in editor scenario (when building Case); the forecast is visual on the map. This does not affect benchmark inputs and tables..
- The closure on the map covers one block (the area between intersections), and not the entire street.
- In preset `kazan-night` uneven plan: at night V1 rides ~163 min, V2 and V3 — ~15 min. The solver minimizes the distance (requirements metric), makespan only resolves draws.
- Congestion rates by road class and deceleration in rain/snow (−15% / −30%) — our assumptions.
- In a benchmark, the closures are known in advance (that’s how the evaluator is designed), and the tables are calculated that way. Live reaction to a new closures - demo function (`planner/live.py`): its result is checked by the same evaluator for Case with added closures, but not included in tables.
- Annealing is a heuristic: optimality has not been proven, only gain greedy.
- Scenario graph on the map of Kazan - conditional projection `x_km / y_km` from the city center, not real streets.
- Scooters on the map (numbers, charge, breakdowns) are generated deterministically for the storefront.
- The scale of cities is a cut for the sake of page speed (no more 500 scooters): in Kazan in 2025 at Whoosh ~4,9 thousand scooters and ~1,4 thousand parking zones. Small towns - not strictly by population (otherwise in Baltasy there would be 3 scooter). parking zones - real points OSM, the number of scooters on them is our model (in the evening near leisure and shopping centers, in the morning they are needed near houses and transport).

---

## 12. Development Tools

- **Claude Code** (desktop application) - writing code, runs, checking pages in the built-in browser (screenshots, console, network requests, window size emulation).
- **Node.js** — only `node --check` to check the syntax of page scripts.
- **git** + GitHub (`dxvlxp/QClaude-team`); needed for delivery GitLab.
- Plugins and extensions are not used in the project code: everything that is connected is listed in [§8](#8-libraries-services-and-data).

---

## 13. What's next

1. ~~Live replanning when closuresping~~ — done (§5.4): click on the road on the benchmark page and on the street on the map.
2. Slides: tables from [benchmark_results.md](benchmark_results.md), route sheets with `bench.html`, slide about someone else's functionality, Pros & Cons, Future Work, everyone's contribution.
3. Mirror in GitLab for delivery.
4. **Generator of scenarios and your own benchmark** — next task, plan in [SCENARIO_GENERATOR.md](SCENARIO_GENERATOR.md): points, scooters, vans, period, traffic, weather, closures → Case JSON and map; custom benchmark are marked `custom: true` / `custom_…` and are not included in the course enrollment tables.
5. ~~traffic affect the plan~~ — made for our solver scenario; weather on the map - visual for now.
6. Condition of scooters in plan: vans that are broken and discharged are picked up, repaired and charged on the way, and serviceable ones are left behind (plan — `.claude/tasks/scooter-rebalancing.md`, «Postponed»).
7. Van balance in the Kazan preset (makespan).
