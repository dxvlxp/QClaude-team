# Scooter rebalancing planner

The planner assigns pickup and delivery jobs to vans, routes them through a directed street graph, and recalculates journeys after a road closure. Development branch: `feature/rebalancing-planner`, based on `claude-plan`.

## Run the offline demo

Use Python 3.10 or later. Run these commands from the repository root. The offline example uses only the standard library.

```sh
git fetch origin
git switch feature/rebalancing-planner
python -B -m unittest -v planner.test_planner
python -B -m planner.demo --seed 42
```

The demo prints both plans as JSON. Append `> plan.json` to save the output. The order of entries in `vans` matches the order of the starting positions. Each stop records its zone node, action (`pickup` or `drop`), quantity, path, arrival and departure times in seconds from shift start, load after service, and distance in metres. Fleet metrics are total distance in kilometres and makespan in seconds. Makespan includes service at the final stop.

## Algorithms

- **Street routing** (`routing.py`). A* minimizes travel time using traffic weights for the selected period. Distance is measured along the chosen path. The heuristic multiplies straight-line distance in graph coordinates by the smallest ratio of travel time to endpoint distance across edges with distinct endpoint coordinates. The triangle inequality makes this a lower bound when all coordinates use the same system. Dijkstra mode uses a zero heuristic. The path cache includes the set of closed directions. Create a new router when traffic weights change.
- **Fleet planning** (`optimizer.py`). Total stock must equal total target stock. The earliest available van takes the pickup–delivery pair with the lowest distance per scooter. The pickup quantity is limited by surplus, demand and van capacity. Simulated annealing moves complete jobs between vans or reorders them within a route. It retains the feasible plan with the shortest total distance, breaking ties by makespan. The initial graph must provide directed paths between the working nodes.
- **Road closures** (`replan.py`). Call `replan_remaining(router, baseline, event_time, {(u, v), (v, u)})` with the output of `report(...)` and the closure time in seconds from shift start. For a one-way closure, pass only the affected direction. A van already on a road finishes that segment and can take a detour from the next junction. Completed stops and onboard cargo carry over. An unreachable stop raises `ValueError`. Compare the updated makespan with the original deadline.
- **Verification** (`test_planner.py`). Tests compare A* travel times with Dijkstra, check stock, capacity and deadline constraints, reject mismatched stock totals, and simulate a closure after pickup while a van is approaching its next junction.

## Offline result

The example uses 160 scooters, two vans, 90 seconds of service per stop, a one-hour deadline and seed 42.

| Plan | Fleet distance | Makespan |
|---|---:|---:|
| Greedy | 19.25 km | 1,587.22 s |
| After annealing | 16.73 km | 2,758.33 s |

Both plans reach every zone target. Annealing saves 2.52 km and increases makespan while staying within the deadline. These results describe a single offline example. The shared course benchmark is a separate evaluation.

## Benchmark solver (`bench.py`, benchmarks_v2)

`planner/bench.py` solves `benchmarks_v2` cases directly in their own units (km, minutes) and outputs the strict Solution JSON. The full description, with why every plan stays valid, the move table, parameters and results, is in [docs/ALGORITHM.md](../docs/ALGORITHM.md) (Russian).

1. Start from the official greedy plan. If greedy misses the deadline (never on the course set, possible on a big city scenario), annealing still starts from its stops and greedy is reported as not complete.
2. Anneal per-van stop sequences with signed quantities (+pickup / −drop). Moves: relocate, swap and reverse inside a route; move or exchange zero-net segments between vans; shift units between visits of one station; split a visit; move part of a pickup→drop pair to another van; and, on medium and hard, ruin & recreate (2% of moves): around one to four nearby stations, remove either every trip (empty van to empty van) that visits them or, half of the time, only the pickup→drop units that touch them (FIFO decomposition of the route; the load between a removed pickup and drop only goes down, so the rest stays feasible), then re-pair the removed pickups and drops by distance, and insert each pair at its cheapest feasible place in any van. This re-pairs sources and sinks freely. Cost: km on the final graph (all closures applied, an upper bound on real km), a 1e-4 tie-break on makespan, and a penalty past the deadline. Temperature falls from 2.0 to 0.02 km. Four restarts are run. Settings were tuned with `python3 -m planner.tune` on a fixed sample (20 easy, 20 medium, 30 hard).
3. Every leg gets explicit `edge_ids`: the shortest-km path that enters each road strictly before its closure minute (label-setting on km and arrival time).
4. Each restart is replayed by the official evaluator. The best complete result is kept, and greedy (with its own edges attached) is the floor, so the output is never worse than greedy.

```bash
python3 -m planner.bench solve benchmarks_v2/cases/hard_daytime_s100.json -o sol.json
python3 -m planner.bench run --out results/ours.csv --solutions results/solutions_ours   # all cases, 8 processes
python3 -m planner.bench summary results/ours.csv                                       # both tables
python3 -m unittest planner.test_bench
```

The run writes two tables, per the shared rules: `edge_ids` (full solutions) and `evaluator_router` (the same stop plans without `edge_ids`). They must not be mixed.

### Reroute log for the visualizer

With explicit `edge_ids` the evaluator records no reroutes, so `visualizer/vizualizator.html` would show no ⟳ markers. `solve -o sol.json` and `run --solutions DIR` therefore also write `<solution>.reroutes.json` (format: `visualizer/VIZUALIZATOR_GUIDE.md` §6.1). Load it through **⟳ Reroute log**. Never pass it to `benchmark.py`, which accepts only `{"routes": [...]}`.

A leg counts as a reroute when the path a van would choose at departure, knowing only the roads already closed (shortest km), enters a road at or after its closure minute, and our path avoids it. The marker sits at the node where our path leaves that naive path, at the minute the van reaches it. `old_edge_ids` and `new_edge_ids` are the two paths from that node. On the nine `edge_*` control cases the count equals the evaluator router's `reroute_count` (tested). Reroutes are rare in the set: closures happen in minutes 1–7 and seldom lie on a van's path.

To view a case, run the `visualizer` entry from `.claude/launch.json` (static server on port 8766), open `/visualizer/vizualizator.html`, and load the case, `results/solutions_ours/<id>.json` and `<id>.reroutes.json`.

`Net(case, sources=…)` builds shortest-path rows only from the nodes the solver prices legs from (stations and van starts). Results on the course set are unchanged, and a city graph of a few thousand nodes takes a fraction of a second instead of ~17 s.

## Live re-planning (`live.py`)

A road closes while the vans drive, and nobody knew about it in advance. `replan(case, solution, minute, edge_ids)`:

1. Replays the current plan with the official evaluator and takes each van's state at `minute`: stops done, load, position. A van in the middle of a road finishes that road first.
2. Adds the closure to the case as an event at `minute`.
3. Keeps what is done. For the stops left, tries a shorter order (relocate / swap descent within capacity) and gives every leg a new shortest-km path that enters roads only while they are open. Builds the plan with the new order and with the old one.
4. Replays both with the official evaluator on the case with the new closure and returns the better one, with metrics before and after and a reroute log.

Stops are not moved between vans and amounts stay as planned, so the answer comes in ~15 ms on a hard course case and ~0.3 s on the Kazan graph. If the closed road is the only way to a station, it raises `ValueError` with a message saying so.

```bash
python3 -m pytest planner/test_live.py -q
```

The site uses it through `server.py`: `POST /api/replan` (benchmark page: click a road during playback) and `POST /api/replan-map` (city map: click a street; also re-solves the plan for another time of day's traffic).

## Kazan map integration

The map's city presets (`mockup/build_scenarios.py`) and editor scenarios are solved by `bench.solve` on the city's own streets. The Kazan default is `kazan-night` (180 scooters, 20 zones, 4 vans, valid under the course rules). The preset graph keeps, for every pair of stations, the shortest path and a second path that avoids the first one's roads, so a closed street leaves a detour. `<id>.case.json` holds the case and our plans for all four times of day. The 500-scooter Kazan demo (`mockup/build_data.py`) still uses its illustrative networkx plan and is labelled "mock plan" on the map.

The older library in this folder (`routing.py`, `optimizer.py`, `replan.py`, `demo.py`) was the first planner for the map and is not used by the benchmark solver.

## Remaining work

- Moving stops between vans when re-planning (annealing on the rest of the plan with the done part fixed), for detours that miss the deadline or a station cut off.
- A makespan mode: today makespan only breaks ties, so a plan can leave one van driving much longer than the others (`kazan-night`: ~163 min against ~15).
- Scooter condition in the plan (pick up broken and low-battery scooters, repair and charge them on board).
