# Hackathon: Smart rebalancing and routing of shared scooters

## Goal
A prototype of a system for a kick-sharing operator: distribute vans into zones, build routes based on a city graph with traffic, reschedule the route when the road is blocked in real time, show simulation and results on benchmark.

Source of technical knowledge: `Week 14 Lecture Slides.pdf`, slides 15–25 (updated in main 01.12) and a short summary `HACKATHON.md` in main.

## Deadlines (December 2026)
| When | What | Who |
|---|---|---|
| **02.12, 19:00** | Team composition (name + IU-mail 5 people) in total PDF in Telegram-chat | captain |
| **03.12, 08:50** | `TeamName.PDF` in Moodle (one person) | E |
| **03.12, s 11:00** | Protection: 10 min + 5 min Q&A, everything in person, live demo | everything |

The code is at GitHub (`dxvlxp/QClaude-team`), and on the slides you need a link to **GitLab**. Before submitting, make a mirror on GitLab: private before the deadline, public after.

## Problem model
- **City:** simplified graph. Nodes are intersections, some nodes are zones with the type (residential, hub, university, business, mall, park, nightlife). At the edges **two weights**: travel time (with traffic) and **length** (for distance).
- **traffic:** `weight = base weight × coefficient(slot, edge)`. Slots: morning 7–10, day 10–17, evening 17–22, night 22–7.
- **Locks:** set of closuresped edges, changes during simulation.
- **Imbalance:** for each zone `current` and `target` to next slot. `delta = current − target`: if it’s more than zero, there’s a surplus (take it away), if less, there’s a deficit (bring it in). Excess amount ≥ deficit amounts.
- **Scooters:** in the city **150–200** pieces Rent 10–12 min, charge 20–50 km (40–75 min), automatic charging.
- **Vans:** 2–5 pieces, capacity 10, **empty at the beginning**, everyone has a starting position (depot).
- **Optimization goal:** eliminate all imbalance **on time** (until the start of the next slot), respect the capacity at each site, **minimize total distance**.
- **Two required metrics:** (1) makespan — time until last van is completed; (2) **total distance** — sum of distances of all vans.
- You don't have to model pedestrians, cars, weather, breakdowns, or refueling vans..

## Algorithms (from the course Intro to AI)
| Subtask | Algorithm | Why |
|---|---|---|
| The shortest path between zones | **A\*** (heuristic - Euclidean distance / max. speed), for comparison Dijkstra | routes taking into account traffic jams |
| Time matrix zone→zone | Dijkstra from each zone | optimizer input |
| Distribution and order of zones (pickup–delivery VRP with capacity) | greedy construction → **Simulated Annealing** (moves: relocate, swap, 2-opt). Objective function: total distance + penalty if makespan went over time | minimum distance, everything is on time, without exceeding capacity |
| Alternative for comparison | **Genetic Algorithm** (if you have enough time) | slide “comparison of approaches”» |
| Validation check | restrictions like **CSP**: load 0..10 at every step, all deltas are closed | correctness of the plan |
| Road closure | A\* again from the van's current position without the blocked edge (if desired D\* Lite) | real-time replanning |

Your implementations A*, Dijkstra and SA We write it ourselves so that we can explain every line in the defense. We borrow libraries only for UI and schedules. According to the new technical specifications, algorithms not from the course are acceptable, but **«very limited»**, and the stack, libraries and LLM — any. Each participant must understand the general methodology and explain their part.

## Stack (sentence))
- Python 3.11+, without heavy dependencies in the kernel.
- UI and simulation: **Streamlit + Plotly**. Graph map, van animation, “block the road” button, route table.
- benchmark: JSON-files in `benchmarks/`.

## Repo structure
```
core/
  city.py        # graph, zones, traffic jam ratios, blocking
  pathfinding.py # A*, Dijkstra, time matrix
  optimizer.py   # greedy solution + SA (+ GA)
  simulation.py  # step-by-step simulation, blocking events, replanning
bench/
  generator.py   # generation easy/medium/hard
  run_bench.py   # running all benchmark → results.csv
benchmarks/      # *.json
app.py           # Streamlit UI
tests/
```

## General benchmark v2 (received 02.12, is in the repo)
- `benchmarks_v2/` — 1000 scenarios (easy 331: 8 nodes, 2 van, 1 closures · medium 330: 24/3/1 · hard 330: 64/5/2) + 9 control `edge_*`. Inside `benchmark.py` (evaluator `evaluate` + basic `greedy`), `generate.py`, tests, `manifest.json` s SHA-256. `results/` in .gitignore.
- `visualizer/vizualizator.html` + `VIZUALIZATOR_GUIDE.md` — general visualizer: loading Case JSON + Solution JSON, runs by the same evaluator, animates the vans and ⟳ rebuilding. Doesn't build solutions himself.
- `docs/uniform_rules_for_everyone.txt` — uniform rules of comparison.
- **Input:** `nodes`, directed `edges` (`distance_km`, `travel_minutes[morning|daytime|evening|night]`), `stations` (`node_id`, `available`, `target`), `trucks` (`start_node_id`, `capacity`=10, `initial_load`=0), `events` (`at_minute`, `edge_ids` — are closing forever), `period`, `deadline_minutes`.
- **Output:** strictly `{"routes":[{"truck_id","stops":[{"station_id","pickup","drop","edge_ids"?}]}]}`. At the bus stop first drop, then pickup. No need to return to base. `complete` = deficit 0, all stops completed, vans empty.
- **Comparison rules:** main table - explicit `edge_ids` at each site (our A* and bypassing the closures, the path to the closed road = refusal); separate signed table - without `edge_ids` (stop plan only, evaluator router). Do not mix. First `complete`, then `distance_km` and `makespan_minutes`; single point formula not specified.
- **The closures in the benchmark are known in advance** (static run). The evaluator does not check live replanning - we show it separately in the demo.
- **Greedy (verified 02.12):** complete 1000/1000, 0 errors. Average distance: easy 18,4 km, medium 71,8, hard 216,5; makespan 25,0 / 61,8 / 112,1 min. Not optimal in terms of distance (example easy_daytime_s11: 18,30 → 18,15 km exchange of routes). The wording for the slides is in the rules, p. 4.
- Control `edge_closure_detour` our launch: complete, 8 min, 4,9 km, 1 rebuilding - coincides with README.

## Branches (verified 02.12)
- `main`: `HACKATHON.md` (summary of technical specifications in Russian) and updated PDF assignments - taken to `claude-plan` files (we don’t merge).
- `feature/rebalancing-planner` (author LLIuLLIyJIuku): package `planner/` on top `claude-plan`. `claude-plan` rewound to him (fast-forward 53375c7), there are no conflicts. Inside:
  - `routing.py` — `Router`: A* by time (heuristic - direct distance × min. "seconds per unit", acceptable) and mode Dijkstra; path cache taking into account closed directions. Units: meters and seconds. Parallel edges are not allowed.
  - `optimizer.py` — `greedy` (the earliest available van takes a “pick up→drop” pair with a minimum of meters per scooter) and `optimize` — SA: transfers a whole couple to another van/location, keeps the best distance allowable, deadline is tight.
  - `replan.py` — `replan_remaining`: after the closure, the stops made are saved, the van reaches the junction on the edge, then detours.
  - `demo.py` (offline example and `--kazan` on the layout graph), `test_planner.py` — 4 tests, we pass. Offline example: greedy 19,25 km → SA 16,73 km (makespan grew up on time).
- **Discrepancies with benchmarks_v2, which the adapter covers:** its own format (zone nodes instead of `stations`, edge tuples); meters/seconds vs km/minutes; `service=90` s — in the benchmark, loading is instantaneous (need 0); closures in the benchmark are known in advance with `at_minute` — the paths must be built taking into account the moment of entry, otherwise the evaluator will reject `edge_ids`; SA does not change pairs and quantities (only permutations).

## Contracts between modules (DEPRECATED 02.12 — input and output formats are now benchmarks_v2, see above)
```python
# Benchmark JSON
{
  "name": "easy_1", "slot": "night",
  "nodes": [{"id": 0, "x": 0.0, "y": 0.0, "zone": "residential" | null}],
  "edges": [{"u": 0, "v": 1, "base_time": 3.5, "length": 820}],  # unoriented; time in min, length in m
  "traffic": {"morning": 1.6, "day": 1.3, "evening": 1.7, "night": 1.0},  # + opt. per-edge
  "zones": [{"node": 0, "current": 14, "target": 6}],
  "vans": [{"id": "V1", "start": 5, "capacity": 10}],           # start empty
  "deadline": 60.0,                                          # min until next slot starts
  "blocked_events": [{"t": 12.0, "u": 3, "v": 4}]           # for demo replanning
}

# pathfinding
shortest_path(city, src, dst, slot, blocked=set()) -> (time: float, length: float, path: list[int])
# We select the path according to the time with traffic, we calculate the length along it for the distance

# optimizer
solve(city, zones, vans, slot) -> Plan
Plan = {"vans": {"V1": [{"node": 7, "action": "pickup", "qty": 6}, ...]},
        "makespan": float, "total_distance": float}   # two required metrics

# simulation
Simulation(city, plan).step(dt) / .block_edge(u, v)  -> events, new routes
```

## Roles (5 man)
| Role | Area of responsibility | Slide on defense |
|---|---|---|
| **A. City and benchmark** | `city.py`, `bench/generator.py`, easy/medium/hard. According to technical specifications **all teams work on one common benchmark**, it is made by one team (+1 point). Or declare yours in chat **today**, or take someone else’s and customize the format | city model and benchmark |
| **B. Finding ways** | `pathfinding.py`: A*, Dijkstra, time matrix, accounting for traffic jams and blockages | A* and traffic |
| **C. Optimizer** | `optimizer.py`: greedy algorithm + SA (+ GA), check restrictions | VRP, SA, comparison |
| **D. Simulation and UI** | `simulation.py`, `app.py`: animation, lock button, replanning live | demo |
| **E. Integration and protection** | `run_bench.py`, results table, presentation, GitLab, delivery to Moodle, timing | Pros & Cons, Future Work, roles |

Distribution of people by roles: _fill in (name → letter)_.

## Phases
| # | Phase | Result (verifiable) | Status |
|---|---|---|---|
| 0 | Organizational | team in PDF up to 02.12 19:00; the roles have been handed out; GitLab-mirror created | ⏳ |
| 1 | Adapter planner ↔ benchmarks_v2 | made in `planner/bench.py` (instead of `case_io.py`): reads Case JSON in benchmark units, gives Solution JSON s `edge_ids`, verified by the official `evaluate` | ✅ |
| 2 | Finding ways | `Net.leg` in `planner/bench.py`: the shortest route in km, the edge is allowed only if we enter before it `at_minute` (tags “km, time”, exactly); 9 control `edge_*` complete | ✅ |
| 3 | Optimizer | annealing by stop sequences with signed quantities in `planner/bench.py`, 4 restart, the best according to the official evaluator, greedy — lower limit | ✅ (run numbers - in “Current state”») |
| 4 | Demo | layout accepts scenario: `server.py` + “scenario” block on the page (select from a set / download Case JSON, comparison with greedy, download Solution JSON). Remaining: live replanning when closures for protection | 🔄 |
| 5 | benchmark + presentation | `results.csv`: two tables (with `edge_ids` and without), complete, `distance_km`, `makespan_minutes`, working time, our method is against greedy; PDF with all required slides | ⏳ |

Phases 2, 3 and 4 are coming **in parallel** after phase 1: contracts are fixed, D and C while they are working on plugs.

### Timeline
- **01.12 evening:** phase 0 + phase 1 (A immediately, the rest write stubs for contracts).
- **02.12:** phases 2–4 in parallel; to 18:00 integration; 19:00 — team roster deadline.
- **02.12 night:** phase 5, running benchmark, slides, rehearsal on 10 minutes.
- **03.12 up to 08:50:** PDF in Moodle.

## Required slides (checklist))
- [ ] Responsibilities and **actual contribution** each (please also indicate absence of participation)
- [ ] Problem model and algorithms
- [ ] Results of the general benchmark: distribution of zones by vans, route sheet for each (order of stops, routes, travel time), **makespan and total distance**
- [ ] Pros & Cons
- [ ] Future Work
- [ ] Link to GitLab
- [ ] What functionality of other commands were used (if used?)

### Evaluation (10% course)
benchmark demo 3% · explanation of methodology and algorithms 2% · personal contribution 2% · presentation quality 1% · Pros & Cons 1% · Future Work 1%. Bonus: +1% for extra functionality, +1 point for the team that made the overall benchmark.

On defense, a must: live simulation with road closures during the trip and a new route. Everything is in person (except for confirmed DoE). The order and audience will be announced before 10:30.

## Solutions
- 01.12 — algorithms: A* + Dijkstra, greedy + SA (GA optional). Everything from the course, everything can be explained.
- 01.12 — UI on Streamlit: the fastest way to an interactive demo with road blocking.
- 01.12 — according to the updated technical specification: goal SA — **total distance** subject to deadline (before — makespan); the second metric is distance instead of total time; the ribs gain length; the vans start empty; scooters 150–200.
- 01.12 — branch `claude-plan` for plan; we write the code in separate branches by role, merge it into main.

- 01.12 — visual (proposal, awaiting confirmation): real graph of the center of Kazan via **OSMnx** + page on **deck.gl/MapLibre**. There is a layout in `mockup/`. If we accept - instead Streamlit we do FastAPI + this page.
- 01.12 — style: **serious, no neon**. Default light theme, subdued palette, top view.
- 01.12 — style UI: **iOS 26 Liquid Glass** — transparent panels with glare and bright edging, capsule segments and switches, system font. Icons **monochrome** (their SVG in the spirit SF Symbols); color only for data: vans (point, loading lane, marker ring), zone status, closures. On a dark map and satellite, the interface itself switches to the dark version.
- 01.12 — The map has its own icons, in the spirit of navigation maps: a colored pin with a rounded square and a white pictogram (van, scooter area, accident). Scooters on distant zoom - points, from zoom 14.5 — round icons. We do not copy Yandex branded icons.
- 01.12 — layout performance: the map is redrawn only when changes are made (on pause ~0% CPU instead of ~50%), animation and weather particles — 30 c/s. The main expense is the blur of glass panels on top of the moving map: without it during playback 21% against 61%.

- 02.12 — take a general benchmark `benchmarks_v2` and a general visualizer instead of its own generator and format: this is what the technical specifications require (all commands on one benchmark), and the evaluator is already checking our output. Your generator and old contracts have been cancelled. On the slide “functionality of other commands” indicate benchmarks_v2 and vizualizator.html (author to clarify).
- 02.12 — main result table - with explicit `edge_ids` (checks our A*), the second signed - without them.
- 02.12 — We write the benchmark solver as a separate module `planner/bench.py`, and not through `Router`/`optimizer` partner: the benchmark has its own units (km, min), service=0, closures based on entry time, and SA the partner does not change the pair “from where → where.” We don’t touch the partner’s code.
- 02.12 — representation of the solution - a sequence of van stops with a signed quantity (+ pick up / − unload), without pairs “source → destination”: this is how annealing itself redistributes who is carrying whom, and glues the trips together until 10 scooters. The distance in annealing is calculated according to the graph after all closures (upper estimate), the exact paths are calculated when issuing.
- 02.12 — way to `edge_ids` — the shortest in terms of km (the goal is distance), and not the fastest, like the evaluator; time with plenty of margin (≥180 min at makespan ~1 h).
- 02.12 — We select annealing restarts according to the official evaluator, and not according to our own estimate: closures in minutes 1–7, and the first trip on still open roads are shorter than the estimate.
- 02.12 — website: `server.py` on the standard library Python (without FastAPI) distributes `mockup/` and solves scenarios; the answer is in the format `data.json`, therefore, the rendering of the page remained almost unchanged. We draw the scenario graph on top of Kazan (projection `x_km`/`y_km` from the center), stations - zones by type.

## Postponed: Weather and traffic affect plan (decided) 02.12)
Now it's **only visual**. The solver does not see the weather. traffic are included in the demo plan of Kazan once (night coefficient in `build_data.py`), The slot switch on the page only recolors the layer. In the benchmark, road times by period are taken from the scenario (`travel_minutes`), The route is selected by km.
Do **after** benchmark and only in demo mode: we do not touch the benchmark inputs and tables, otherwise the result is incomparable with other commands.
- Weather: travel time × weather coefficient in the middle of the road per hour of travel → changes makespan and moments of passage of closures.
- Day period: the switch recalculates the plan (we solve the scenario with a different `period`), not just the layer color.
- Show: "into the snow" makespan +N min, different route" - for a bonus 1%. Convenient to do together with live replanning (the same recalculation of the plan on the fly).

## Postponed: state of scooters in plan (user's idea 02.12, do AFTER edits according to technical specifications)
Only in the application (city map), we don’t touch the benchmark - otherwise it’s incomparable with other teams. This is a conscious refusal to simplify technical specifications №2 (automatic charging) and №7 (we ignore breakdowns) - the technical specifications allow this for the sake of additional. functionality.
- Broken and low-charge scooters in the zone are not considered accessible: the zone's target is closed only by those that are functional and charged..
- The van is required to pick them up; in the van repairs and charges (assumption: workshop and charging on board, repair/charge time N min); unloads already serviceable and charged ones in a new zone.
- For the solver: the zone has two types of offers - “bad” (obligatory to take) and an excess of good ones; Unloading the “former bad guys” is possible only if they have been in the van ≥ N min (or we think that they are on time for the trip - check on the data).
- There is already data on scooters: `makeFleet()` in `mockup/index.html` (charge, breakdown) - you need to transfer the generation to the server (`build_city.py` / scenario) so that the solver can see them.
- Show: scooter in van changes color (red → green), in log «V3 repaired 2, charged 3», "Repaired/Charged" tiles».

## Add. functionality (bonus 1%, user's wishes)
### Incident data (road closures)
We hide the source behind the interface `IncidentSource.get(bbox, t) -> [blocked_edge]`, so that sources can be changed without kernel changes.
1. **Simulator** (by default, needed for the demo in any case): random accidents and scheduled repairs + click on the street on the map.
2. **OSM**: tagged roads `highway=construction`, `access=no`, `barrier=*` — real repairs from OpenStreetMap, stretch through OSMnx offline.
3. **External API traffic jams and incidents** (TomTom Traffic Incidents, HERE Traffic etc..): ⚠ **not verified**, Is there coverage of Kazan and access from the Russian Federation? Yandex and 2GIS open API As far as we know, there are no incidents - check.
### Scooter data
Same approach: `ScooterSource.get(t) -> [{id, lon, lat, battery}]`.
1. **Synthetics** (default): trip generator by slots (OD-matrix “zone type → zone type” for morning, afternoon and evening, trip duration 10–12 min). We get a realistic location of each scooter on the streets.
2. **Open feeds GBFS** (kicksharing standard, published Lime, Dott, Voi etc. in Europe): you can calibrate the distribution. ⚠ **not verified**, are there any open feeds? Whoosh or Urent in Kazan - most likely not.
### traffic and driving times
Edge weight - time: `tt = length / speed_osm × k(slot, road class) × edge spread`.
- **Base speed**: from OSM `maxspeed`, where there is no tag - average by road type (`osmnx.add_edge_speeds` / `add_edge_travel_times`). Offline and free.
- **traffic**: multiplier by day slot (morning / afternoon / evening / night) and road class (highway / average / local): evening on highways ×2.1, night ≈ ×1.0. Plus deterministic spread along the edge and rare “hot spots”» ×1.6. The values are our assumption, in defense we say this directly.
- **External API** (optional): TomTom Traffic Flow (free key, ⚠ coverage of Kazan and access from the Russian Federation have not been verified). Yandex and 2GIS open API no traffic jams. If API works - cache the image in JSON, the offline model remains a backup.
- Plan for technical specifications nightly (23:00 → 07:00), so the scheduler takes the night slot; the remaining slots are for demos and experiments (“what if you bring it in the evening»).
### weather
- **By zones, not by one point**: mesh 7×5 points above the city (step ~6–7 km), hourly per 48 h → `mockup/weather.json` (script `mockup/weather.py`). Between points - bilinear interpolation.
- Source — **Open-Meteo** (free, multipoint request). Yandex Weather decided not to connect (01.12): need a key, Open-Meteo enough.
- For the planner: function “weather at point and hour” → multiplier k `tt` edges (by the middle of the edge and travel time), rather than a general multiplier for the entire city.
- Impact on van speed: rain −15%, snow −30%, fog −15%, thunderstorm −20% (assumption). In the planner - the common factor k `tt`. Later, the weather can also be taken into account in demand (in the rain there are fewer trips).
### Map
- Switches: **2D / 3D** (tilt + volumetric buildings), **diagram / satellite**, **graph layer** (nodes and edges that he operates on A*), **light/dark theme**.
- **Each scooter is a separate point** on the sidewalk around the zone, without clustering or heaps. They took it - the dot disappears and drives off in a van. Unloaded - appears in a new zone.
- Let's try everything at once in the layout (`mockup/`).

## Mockup (`mockup/`)
- `build_data.py` unloads OSM-graph **throughout Kazan** (7804 node, 19103 edges, cache in `mockup/.cache`), 20 zones by district (155 scooters → goal 142), 5 vans, traffic on slots on each edge. Builds **mock** greedy plan for networkx-Dijkstra (not ours A*/SA), plus one accident with a detour → `data.json`.
- `index.html` — map, van animation, zones, log, accident toast, timeline, distance. Layer **traffic jams** with slots Morning / Day / Evening / Night, block **weather by zone**: BitmapLayer rain/snow zones from `weather.json`, rewind 48 h with the slider or synchronously with the plan clock, scenarios Clear / Rain / Snow (demo front), particles only in zones (snow - falling snowflakes), the van in the precipitation zone has the status "rain" −15% / snow −30%». Zones on the general plan are glued together into groups by region if the captions fit; on the right are collapsible sections Districts and zones / Vans / Incidents / log, click on a line or a group - fly to the object. The zone area is set manually in `DISTRICTS` (index.html). Each scooter has a number and parameters (charge, signal duration, breakdown, model, downtime, trips, distance, maintenance) - generated deterministically in `makeFleet()`; `fleetAt()` loses events and moves scooters between zones and vans. Listings in revealed areas and vans, card by click. Markers are drawn without depth testing, so that 3D they were not cut. Weather in the layout - only view (layer, particles, caption "rain" −15%» at the van): neither time nor makespan, neither the plan changes from her.
- Launch: `.venv/bin/python mockup/build_data.py`, then `python3 server.py` (distributes `mockup/` and solves benchmark scenarios; `.claude/launch.json` on it too).

## Current Status
- On `main` (origin) now README, updated PDF and `HACKATHON.md`; local branch `claude-plan` I haven’t pulled up these commits yet (the terms of reference have been read and taken into account in the plan).
- Layout according to the new technical specification: all of Kazan, 155 scooters, 5 vans, distance tiles, traffic, weather. Checked in the browser, no errors in the console. Last run: makespan 40 min 37 s, distance 90,6 km, accident on the Kremlin dam (+3,7 km of detour).
- The layout is launched in `origin/claude-plan` (83fc4fd). Weather by zone (`weather.py`, `weather.json`, edits `index.html` and README) — checked in browser, **not committed**.
- Switches work in the layout 2D/3D, diagram/satellite, graph, light/dark theme (tested in the browser, no errors in the console). Each scooter is drawn as a separate dot on the sidewalk (slots across 7 m, minimum 9 m between points).
- Right panel: districts → streets (each one collapses, when opened, we fly to the zone) → scooters; in vans, scooters open into a card. All lines on the common CSS-grid `.gr` (6 columns, level indentation through `--ind`), panel 370 px. Scooter icon color = charge (<20 red, <40 orange, otherwise green); selecting a street zooms in 17.2, scooter - up to 18. Vans: capsule icon “scooter + number in the back” next to the van, camera tracking (`follow`, `followStep` in a cycle, removed drag/✕). The page state is saved in localStorage (`saveState`/`restoreState`, key `qclaude-mockup-state-v1`, reset — `?reset` in the address). Tested in browser, not committed.
- 02.12: `claude-plan` rewound to `feature/rebalancing-planner` (locally, not running: on 2 commit ahead origin/claude-plan). From main taken `HACKATHON.md` and PDF.
- 02.12: added to repo `benchmarks_v2/`, `visualizer/`, `docs/uniform_rules_for_everyone.txt` (not committed). The benchmark tests pass, the evaluator and greedy verified.
- Sources of incidents and data about scooters are only recorded in the plan so far, they are not in the code.
- 02.12: **benchmark solver is ready** — `planner/bench.py` (+ `planner/test_bench.py`, 3 test; with partner tests 7/7 OK). Run 1000 scenarios: complete 1000/1000 in both tables, 0 errors; shorter distance greedy in 992, equal to 8, longer — 0. Average km (edge_ids): easy 18,39 → 8,27; medium 71,80 → 22,26; hard 216,46 → 52,64; makespan also below (hard 112,1 → 67,5 min). Tables — `docs/benchmark_results.md`; CSV and summary — `results/ours.csv`, `results/summary.md` (in the repo); 1000 Solution JSON — `results/solutions_ours/` (in .gitignore).
- 02.12: **the site accepts scenario** — `server.py` (repo root, stdlib): `/api/cases`, `GET /api/solve?case=<id>`, `POST /api/solve` (Case JSON). B `mockup/index.html` "Scenario" block · benchmarks_v2»: select from a set, download Case JSON, our comparison/greedy, download Solution JSON; `?case=<id>` in the address; several closures (`D.closures`) on the map, in the log and incidents; The scenario has its own state key. Tested in browser (hard_daytime_s100, loading edge_closure_detour, demo plan), no errors in the console. `.claude/launch.json` launches `server.py`.
- 02.12: the site is divided into two sections. **`mockup/bench.html`** — benchmark only: select/load scenario, input, ours vs. greedy, graph diagram with playback, route sheets with `edge_ids`, recruiting total (`/api/bench`, `/api/summary` in `server.py`). **`index.html`** — map of Kazan with everything else; The scenario block has been removed from it, replaced by the “benchmark” link»; `?case=<id>` still shows the scenario on the map. Tested in browser, no errors.
- Recheck 02.12: everything 1000 saved solutions are run through `benchmark.py evaluate` (CLI, separate processes) — 1000 complete, everyone has `edge_ids`.
- All this is committed and pushed into `origin/claude-plan` (02.12).

- 02.12 evening: **log ⟳ for the new visualizer.** `visualizer/` updated to the sent version (third entry — reroute log). `bench.reroutes(case, sol)` writes `<solution>.reroutes.json` from `solve -o` and `run --solutions`. Rebuilding = the section where the path “along known exit closures” (shortest in km) enters the road after it is closed, and our path bypasses it; ⟳ — at the divergence point. On 9 `edge_*` the number matches `reroute_count` router evaluator (test), `edge_closure_detour` — one to one as an example in the instructions. On hard rebuilds are rare (5 from 330). Tested in visualizer (hard_evening_s72: complete, 52,84 km, ⟳ 1). Config `visualizer` in `.claude/launch.json` — static on 8766.
- 02.12 evening: annealing reserve — ×4 iterations for 8 hard give −3,5% km (52,05 → 50,20). The next improvement to the algorithm is stronger moves (transfer of chains, LNS) or more iterations per hard.

## Next step
Let's go to the benchmark (decided 02.12): bring the solver to pass stably and honestly. Weather and traffic are in “Postponed”. Live replanning during closures is a must for protection after the benchmark. Commit and push - when the user says.
