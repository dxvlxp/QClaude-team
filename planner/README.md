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

`planner/bench.py` solves `benchmarks_v2` cases directly in their own units (km, minutes) and outputs the strict Solution JSON.

1. Start from the official greedy plan.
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

## Kazan map integration

Install the map dependencies and run `python -m planner.demo --kazan --seed 42`. The first run needs access to OpenStreetMap. The adapter in `demo.py` uses the graph and nighttime weights from `build_data.py`. [Map setup](../mockup/README.md)

The mock scenario has 155 scooters and 142 target spaces. The adapter allocates the remaining 13 target spaces to the railway station (+4), Kazan Federal University (+3), Kozya Sloboda metro station (+3), and Severny Vokzal metro station (+3). This is a scenario assumption.

To connect the UI, map each `zone_node` in `optimized.vans` to its mockup zone index, recover street geometry from each graph edge's `coords`, and emit the existing `trip` and `legs` structures. On a closure, call `replan_remaining` and display the metrics from its result. The current HTML plays the prepared `data.json`. The full Kazan graph still needs an integration run.

## Remaining work

Connect the UI closure event and route export, then run the shared benchmark with several seeds. Annealing requires a feasible greedy starting plan. A greedy deadline miss therefore leaves feasibility unresolved. The current neighbourhood preserves pickup–delivery pairs and quantities. Future improvements include changing those pairings and reassigning unfinished jobs if a detour causes a deadline miss.
