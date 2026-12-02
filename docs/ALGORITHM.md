# How the QClaude algorithm works

A complete description of the solver: what it receives as input, how it builds the plan, why the plan is always valid, how it rebuilds when the road closes during a trip, and how it relates to the site. Code: [`planner/bench.py`](../planner/bench.py) (solver), [`planner/live.py`](../planner/live.py) (live replanning), [`server.py`](../server.py) (API for the site).

## Contents

1. [The task in terms of a benchmark](#1-the-task-in-terms-of-a-benchmark)
2. [General scheme](#2-general-scheme)
3. [Road graph and paths](#3-road-graph-and-paths)
4. [How the plan is written](#4-how-the-plan-is-written)
5. [Initial plan: the course greedy baseline](#5-initial-plan-the-course-greedy-baseline)
6. [Simulated Annealing](#6-simulated-annealing)
7. [Ruin & recreate](#7-ruin--recreate)
8. [Paths with edge_ids and selecting the best plan](#8-paths-with-edge_ids-and-selecting-the-best-plan)
9. [Log ⟳ for visualizer](#9-log--for-visualizer)
10. [Road closures during a trip](#10-road-closures-during-a-trip)
11. [City map: presets, click closures, traffic](#11-city-map-presets-click-closures-traffic)
12. [Parameters and how they were selected](#12-parameters-and-how-they-were-selected)
13. [Results](#13-results)
14. [Runtime](#14-runtime)
15. [Course algorithms](#15-course-algorithms)
16. [Limitations and what could be improved](#16-limitations-and-what-could-be-improved)
17. [Code map](#17-code-map)

---

## 1. The task in terms of a benchmark

**Input** — scenario (Case JSON, `benchmarks_v2`):

- directed road graph: each road has a length `distance_km` and travel time `travel_minutes` by period of day (morning, afternoon, evening, night) - this is how traffic are included in the problem;
- stations (parking zones): how many scooters are there (`available`) and how much is needed for the next period (`target`); amount `available` equal to the sum `target`;
- vans: start, capacity 10, leaving empty;
- closures: from minute `at_minute` on the roads `edge_ids` you can no longer enter;
- period of day and time `deadline_minutes`.

**Output** — Solution JSON: for each van a list of stops `{station_id, pickup, drop, edge_ids}`. At the stop, first unload, then load. `edge_ids` — exact route along the roads from the previous stop.

**What is required** (Technical specifications, slides 21–23):

1. Eliminate all imbalances without exceeding capacity, with minimal total distance.
2. For each van - the order of zones and the route along the graph, taking into account traffic jams.
3. If a road closes during a trip, reschedule quickly.

**Metrics:** metric 1 — makespan (when the last van finishes), metric 2 — total distance in km. We minimize distance and makespan use only to choose between plans with equal distance (see. [§6](#6-simulated-annealing)).

The solution is verified by an official course evaluator `benchmarks_v2/benchmark.py evaluate`. It plays the vans by time and rejects the plan if the van enters a closed road, the path is not connected, the loading is beyond 0..10 or the van is late on time.

---

## 2. General scheme

```
Case JSON
   │
   ▼
Net: graph with closing minutes, shortest routes from stations and starts (Dijkstra by km)
   │
   ▼
course greedy baseline ─► starting routes [[station, ±q], …]
   │
   ▼
simulated annealing × 4 restart
   (8 types of moves + ruin & recreate on medium/hard;
    cost = km according to the graph after all the closures + 1e-4·makespan + penalty for time)
   │
   ▼
ways with edge_ids: the shortest route by km entering each road before it closes
   │
   ▼
official evaluate() of each option → the best; greedy — lower limit
   │
   ▼
Solution JSON (+ log ⟳ for visualizer)

The road was closed during the trip:
current plan + minute + road ─► live.replan() ─► new plan from now on ─► evaluate()
```

---

## 3. Road graph and paths

Class `Net` ([bench.py](../planner/bench.py)).

**Static paths.** For each required source node (stations and van starts), it starts Dijkstra in pairs (km, minutes) per **final** graph where all closures have already occurred. The resulting matrices `D[s][t]` (km) and `T[s][t]` (minutes) and an ancestor tree to restore the path. Annealing calculates the cost only from these matrices: it's fast (O(1) per section), and km according to the final graph is the upper estimate of the actual distance, because before the closure the road is still open and the path can only be shorter.

Lines are built only from stations and starts (`Net(case, sources=…)`): the solver does not need paths from other nodes. On the course graphs (up to 64 nodes) this does not change anything. On the graph of Kazan (about 6000 nodes) construction takes a fraction of a second instead of 17 s and hundreds of megabytes.

**Exact route of the site** — `Net.leg(s, t, m0)`: shortest **by km** way out `s` in `t` upon departure per minute `m0`, on which every road enters **strictly earlier** minutes of its closing (so the evaluator thinks). This is a tag search (km, arrival) with the discarding of dominated marks: a mark is worse than another if it has both km and time no less. The search is accurate, because the closures are constant (the road does not open back up), and there is no benefit from waiting on the spot. If the departure is later than the last closures, a ready-made path from the static tree is taken.

**Why by km and not by time?.** The purpose of the technical specification is distance, and the period with a margin (no less 180 minutes at makespan about an hour for hard). Travel time (including traffic) is included in makespan, on time and whether the van will have time to cross the road before it closes.

---

## 4. How the plan is written

Van Route - List of Stops `[station, q]`: `q > 0` — pick up `q` scooters, `q < 0` — unload `|q|`. There are no “from → where” pairs: annealing itself decides which sources supply which destinations, combines smaller trips into loads of up to 10 scooters and alternates loading and unloading.

**Why is every plan from annealing valid?:**

- Starter plan (greedy) determines how much each station gives or receives, and this eliminates all imbalances.
- All moves only rearrange stops, move scooters between visits **the same** stations or carry loading along with its unloading. Therefore, the result for each station does not change: the imbalance remains eliminated for any move.
- They pick up only at stations with a surplus, unload only at stations with a deficit, so the station’s flow does not go into the minus in any order.
- `feasible(r)` checks the rest: loading after each stop from 0 up to 10, at the end the van is empty. A move violating this is discarded..
- `normalize(r)` merges neighboring stops at one station and removes empty ones.

---

## 5. Initial plan: the course greedy baseline

`benchmark.greedy` from the course package: stations are visited in descending order of deficit. For each, a pair “source with excess + van” is selected, which will get there first (if there is equality, less km per scooter). The van picks up `min(surplus, deficit, 10)` scooters and immediately delivers them. The results are “pick up → unload” trip from one source. The plan is complete, but long: on hard on average 216 km.

At all 1000 course scenarios greedy meets deadline. In city scenarios (Big Kazan in the morning, window 180 minutes) greedy may be late. Then annealing still starts from its stops, and greedy marked as incomplete (`complete: False` and error text).

---

## 6. Simulated Annealing

`anneal(pb, routes, iters, seed, …)`.

**Cost** (`Problem.total`):

```
sum of km for all vans  +  0.0001 × makespan  +  100 × (minutes late)
```

Km and minutes - using static matrices `D`, `T`. Weight makespan so small that it only resolves runs ties. The penalty for being late is so high that a plan with a delay loses to any plan without a delay..

**Move per iteration.** First with probability `RR` (2% on medium and hard, 0 on easy) done ruin & recreate ([§7](#7-ruin--recreate)). Otherwise - one of eight regular moves:

| Move | Share | What does |
|---|---|---|
| Transfer | 15% | remove the stop and insert it somewhere else on the same route |
| Exchange | 10% | swap two stops on the route |
| Reverse | 10% | reverse a route segment (2-opt) |
| Transferring a segment | 20% | cut a segment with zero load total (for example, an entire trip) and paste it into any route |
| Exchange of segments | 10% | exchange such segments between two vans |
| Scooter shift | 13% | move some scooters between two visits to the same station (including in a different van) |
| Splitting the visit | 8% | split the visit into two and place the second one somewhere else on the route |
| Transferring a pair | 14% | pick up the “loading → unloading” part from the route and insert it into another van (loading before unloading) |

Zero-sum segment (`zero_ends`) — a piece of the route after which the load is the same as before it. It can be rearranged entirely without breaking the loading of the rest of the route.

**Acceptance.** Accept a candidate if it is no worse than the current plan. If its cost is worse by Δ, accept it with probability `exp(−Δ / T)`. Temperature decreases geometrically from `T0 = 2.0` to `T1 = 0.02` km over the run. Retain the best plan found.

**Iterations:** easy 30,000; medium 150,000; hard 250,000. Run **4 restarts** with different seeds (`seed·101 + k`), each initialized from greedy, and retain the best result.

---

## 7. Ruin & recreate

`ruin_recreate(pb, routes, rnd)` is a large neighborhood move within annealing. Ordinary moves change one or two stops; this move rebuilds part of the plan and reconsiders **which sources should supply which destinations**.

1. **Destroy.** A random station from the plan is taken and also 0–3 closest to it (total 1–4). From all routes, everything that concerns them is removed. Half of the moves work in trip, half in pairs (`RR_MODE = "mix"`):
   - **trip** (`trips`): entire trips from empty van to empty if the trip has one of these stations;
   - **pairs** (`route_pairs`): decompose each route using FIFO into pairs of the form “pick up m scooters at A → deliver m scooters to B.” Remove only pairs where A or B is a selected station. The remaining route stays feasible because removing a pair only decreases the load between its pickup and delivery.
2. **Re-pair.** Removed loadings and unloadings are paired again: each unloading (in random order) takes scooters from the nearest removed loadings.
3. **Paste.** Each pair "pick up" k on p → unload k on d» fits into the cheapest acceptable space in any van (`best_pair_insert`): loading positions are moved `i` and unloading `j ≥ i`, with checking the load on the entire segment between them. The search is cut off according to the triangle inequality: if one loading insert is already more expensive than the best found option, we do not look for unloading for this position. So the move costs about 0,3 ms.

The result is annealed as usual: accepted or not at the same temperature.

Added improvements on the second and third rounds: share 2% selected from a sample. More 2% — noticeably longer with a small gain. Separate descent ruin & recreate after annealing (`POLISH`) gave almost nothing and turned off.

---

## 8. Paths with edge_ids and selecting the best plan

`Problem.to_solution(routes, with_edges=True)`. Each section of the route is given an exact route `Net.leg` taking into account the departure time: the van travels according to the time period, and if the road on the shortest route closes before it reaches it, the route bypasses it.

Replay each of the four candidates and the greedy baseline through the official `evaluate` function. Convert greedy's evaluator-generated paths into explicit `edge_ids`. Select the best result using `score`: prefer complete plans, then lower distance, then lower makespan. The selected result is therefore **at least as good as greedy** under this ordering.

The set is checked by two tables (course rules): `edge_ids` — with our ways, `evaluator_router` — the same stops without paths (the paths are chosen by the evaluator, based on time). Tables don't mix.

---

## 9. Log ⟳ for visualizer

With explicit `edge_ids`, the evaluator does not record reroutes, so the course visualizer would show no ⟳ markers. `reroutes(case, sol)` builds a separate log. For each leg, consider the shortest-distance path available at departure, knowing only which roads are already closed. If that path would enter a road at or after its closure time and our path avoids it, record a reroute. Place the marker at the node where our path diverges, at the time the van reaches that node. Tests confirm that the count matches the evaluator's `reroute_count` on all nine `edge_*` control cases.

`python3 -m planner.bench solve CASE.json -o sol.json` writes next to `sol.reroutes.json`. It is loaded into `vizualizator.html` button «⟳ Reroute log».

---

## 10. Road closures during a trip

`planner/live.py` exposes `replan(case, solution, minute, edge_ids)`. Course benchmark closures are known in advance. Live replanning implements the third assignment requirement: a previously unknown road closure occurs at `minute`, while the vans are already moving.

1. **Recover the van states.** Replay the current plan with the official `evaluate` function. At `minute`, extract each van's completed stops, load, and position. A van already on a road finishes that segment, so its new path starts at the next junction at its arrival time (`states_at`).
2. **Add the event.** Add the new closure to the Case at this minute (`with_closure`), preserving previous closures.
3. **New balance plan** (`_build`):
   - stops made do not change;
   - for the remaining stops, a shorter order is sought: descent along the “transfer” and “change” passages along static km, while the load does not exceed 0..capacity, the van at the end is empty (`better_order`);
   - each section has a new path `Net.leg` from the current location of the van, entering the roads only before they are closed; the first new section continues the roads already traveled on the current section, so that the stop path goes from the previous stop without a break.
4. **Validate.** Build one candidate with the improved stop order and another with the original order. Replay both with the official `evaluate` function on the Case containing the new closure, and keep the better result.

**Answer:** updated Case and solution, evaluator replay, before and after metrics, log ⟳ (who goes around, who changed the order).

**What is not done deliberately** (the answer is needed in a split second): stops are not transferred between vans, quantities do not change. If a closed road is the only access to the station, the plan does not change, and the answer explains this («V1 cannot reach Tonnel … the closed road may be the only way in»).

Several closures in a row are applied in turn, each to the plan after the previous one.

**Where is it used?:**

- `POST /api/replan` — benchmark page: click on the road on the diagram during playback;
- `POST /api/replan-map` — city map: click on the street.

**Speed:** about 15 ms per hard-course scenarios, approx. 0,3 s on the graph of Kazan.

**Check:**

- 37 from 40 random medium/hard Scenarios with closures on the van's path were completed completely, closed roads were not used. The remaining three are a test error, not a replanning error: a minute ≈ 0, the van pulled in before closing;
- `planner/test_live.py`: blockage on the van's path, control `edge_*`, closures outside all paths, invalid requests.

---

## 11. City map: presets, click closures, traffic

**Presets** (`mockup/build_scenarios.py`) — scenarios on real city streets, solved by the same `bench.solve`.

- Preset graph: the shortest paths between all stations are taken from the city street graph **and for each pair - a second path that does not use the paths of the first**. Without a second track, almost any closures would cut off the station and there would be nothing to go around.
- Kazan by default — `kazan-night` «Night rebalancing · 180 scooters, 4 vans»: 20 real zones, 180 scooters, 103 transport. Fits within the restrictions of the technical specifications and passes the course check (`validate_case`).
- Next to the map data is `<id>.case.json`: Case and our plans for everything 4 time of day. The server reschedules from them.

**Closures by click.** Clicking on the street closes this block (the area between intersections, both sides) from the current minute.

- The map sends `POST /api/replan-map {source, closures: [{minute, street}], period?}`, where `street` — street line number on the map.
- The server matches the number with roads Case (`street_edges` — the same order as when drawing), applies all closures in turn through `live.replan` from the original plan and returns the entire map data.
- The server does not store state, so «Undo» — the same query without the last closures.

**traffic affect the plan.** The switch “morning / afternoon / evening / night” decides the plan again with the travel times of this period.

- The period changes Case, the deadline is taken according to the period window (the rate does not allow the deadline to pass beyond the beginning of the next period), the clock starts from the beginning of the period.
- For the preset plans for everything 4 periods are calculated in advance, the editor's scenario is solved on the fly (about 2 c) and cached.
- Closures made by clicking are superimposed on the new plan.

For `kazan-night`:

| Time of day | distance, km | Makespan, min |
|---|---|---|
| Night (original) | 173,3 | 163 |
| Morning | 185,1 | 138 |
| Daytime | 173,3 | 204 |
| Evening | 183,3 | 243 |

**Editor scenario** are solved with editor limits (up to 1000 scooters and 15 vans) through context `scenarios.limits_for(case)`: evaluator and greedy check this Case according to these limits, and course scenarios - according to the course rules.

---

## 12. Parameters and how they were selected

Constants at the beginning [bench.py](../planner/bench.py):

| Parameter | Meaning | Meaning |
|---|---|---|
| `ITERS` | easy 30 000 · medium 150 000 · hard 250 000 | annealing iterations per restart |
| `RESTARTS` | 4 | independent anneals from greedy |
| `T0`, `T1` | 2,0 → 0,02 km | temperature at the beginning and end |
| `RR` | medium 0,02 · hard 0,02 | share of moves ruin & recreate |
| `RR_MODE` | `mix` | half by trip, half by couples |
| `W_MAKESPAN` | 1e-4 km/min | makespan only resolves draws |
| `W_LATE` | 100 km/min | penalty for being late |
| `CAP` | 10 | van capacity |

Selection - at the stand `python3 -m planner.tune` (fixed sample: 20 easy, 20 medium, 30 hard, seed 2026; 8 processes). Noise between seed on hard about ±0,3 km, so each option was compared on two seed and accepted the change only if the average km is lower and the time is hard no more than approximately 2× from the current one. Temperature 0,4 → 0,002 (was) against 2,0 → 0,02 (became): hard −3% km at the same time.

---

## 13. Results

Averages for complete solutions, table `edge_ids`, everything 1000 full scenario:

| Version | easy, km | medium, km | hard, km |
|---|---|---|---|
| course greedy baseline | 18,39 | 71,80 | 216,46 |
| v0: annealing | 8,27 | 22,26 | 52,64 |
| v1: + temperature, ruin & recreate by trip | 8,24 | 21,74 | 49,41 |
| v2: + ruin & recreate in pairs, 2% | **8,24** | **21,57** | **48,60** |

- v2 against v0 on hard: −7,7%, shorter in 326 from 330 scenarios.
- Shorter than greedy in all 991 regular scenarios. In 8 control `edge_*` the plan coincides with greedy, because greedy there is already optimal. Longer than greedy — in none.
- There is a reserve: ×10 iterations for 8 hard-scenarios give more −4,2% km.

Detailed tables — [benchmark_results.md](benchmark_results.md).

---

## 14. Runtime

Median per scenario at 8 processes: easy ~0,4 s, medium ~4,2 s, hard ~11,6 s.

Almost all the time is spent on Python-Annealing cycle: progress evaluation — O(route length), ruin & recreate — about 0,3 ms. Changes during the trip: approx. 15 ms per hard course, about 0,3 s on the graph of Kazan (of which about 0,1 c - building strings `Net` from stations).

---

## 15. Course algorithms

requirements (slide 20) limits algorithms to course program Intro to AI:

- **Dijkstra** — static shortest paths (`Net._static`);
- **search by tags** (generalization Dijkstra based on two criteria: km and time) - the path taking into account the closing minutes (`Net.leg`);
- **greedy heuristic** — starting plan (course greedy baseline) and reassembly of pairs in ruin & recreate;
- **simulated annealing** — basic plan search;
- **ruin & recreate** — big move **inside** annealing (local search with a large neighborhood), rather than a separate method. This is exactly how we serve it on defense.;
- **local descent** (move / change) - the order of the remaining stops during replanning.

Library `planner/routing.py` (A* by time with acceptable heuristics) - the first version of the scheduler for the map, not used in the benchmark solver.

---

## 16. Limitations and what could be improved

- Annealing is a heuristic: optimality has not been proven, only gain greedy. ×10 they give more iterations −4% on hard: search didn't complete.
- Makespan is not optimized, but only resolves runs ties. Because of this in `kazan-night` at night V1 rides around 163 minutes, and V2 and V3 — about 15. Can add weight makespan as a separate mode.
- replanning does not accommodate stops between vans. If the detour does not meet the deadline or the station is cut off, the plan does not change. The next step is the same annealing, but for the rest of the plan (what was done is recorded).
- Annealing cost - according to the graph after all closures (upper estimate). The exact price taking into account time is only available when displaying paths.
- Python-the cycle is the main waste of time. Acceleration would allow increasing the share ruin & recreate up to 4% (this is still in the sample −0,7% on hard).
- The state of scooters (broken, discharged) is not taken into account in the plan - the next function of the application (`.claude/tasks/scooter-rebalancing.md`, «Postponed»).

---

## 17. Code map

| Where | What |
|---|---|
| `bench.py` · `Net` | graph, closing minutes, lines of shortest paths from the desired nodes, `leg()` — exact path taking into account closures |
| `bench.py` · `Problem` | scenario in solver form: stations and vans by index, transfer between routes and Solution JSON, cost |
| `bench.py` · `normalize`, `feasible`, `zero_ends`, `trips`, `route_pairs` | route operations `[[station, ±q], …]` |
| `bench.py` · `anneal` | simulated annealing: 8 moves + ruin & recreate |
| `bench.py` · `ruin_recreate`, `best_pair_insert` | major move: destroy around stations, pair again, insert into the cheapest places |
| `bench.py` · `solve` | the entire conveyor for one Case: greedy → annealing ×4 → paths → evaluator → best |
| `bench.py` · `reroutes` | log ⟳ for visualizer |
| `bench.py` · `main` | CLI: `solve`, `run` (the whole set, 8 processes, both tables), `summary` |
| `live.py` · `states_at` | condition of each van per minute t by official loss |
| `live.py` · `better_order` | order of remaining stops (descent) |
| `live.py` · `replan`, `_build` | replanning after new roofing |
| `server.py` · `replan_request` | `POST /api/replan` (benchmark page) |
| `server.py` · `map_replan`, `street_edges`, `solved_for` | `POST /api/replan-map` (map): closures by street number, plan for other times of day |
| `scenarios/generate.py` · `limits_for` | editor limits for city scenarios |
| `mockup/build_scenarios.py` | city presets: graph with alternate routes, plans for 4 time of day |
| `planner/tune.py` | parameter selection stand |
| `planner/test_bench.py`, `planner/test_live.py` | solver and redesign tests |
