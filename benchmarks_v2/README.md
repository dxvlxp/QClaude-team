# Scooter redistribution benchmark - version 2

In the archive 1 000 synthetic weekday scenarios. In all **150–200 scooters**, **2–5 vans capacity 10**, At the start the vans are empty. Each city is defined by a weighted road graph. You can only drive along the edges. Each edge has a length in kilometers and separate travel times for morning, afternoon, evening and night.

| Group | Scenarios | Map nodes | Vans | Closures |
|---|---:|---:|---:|---:|
| Easy | 331 | 8 | 2 | 1 |
| Medium | 330 | 24 | 3 | 1 |
| Hard | 330 | 64 | 5 | 2 |
| Test cases | 9 | 5 | 2 | 0–1 |

For normal scenarios `period` denotes the travel period, and the target stock represents the allocation to the next period. The period in minutes is counted from the start of the run. The amount of target inventory is equal to the original inventory. Events close both directions of the selected road, while maintaining the ability to travel via other roads. Loading and unloading are instantaneous, charging is automatic. Returning to base is not required by default.

## Quick start

Needed Python 3. Includes ready-made inputs, test answers, results and sources. The commands below are executed from the folder where the archive was unpacked.

```bash
python3 benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/edge_closure_detour.json benchmarks_v2/results/example_solution.json
python3 benchmarks_v2/benchmark.py solve benchmarks_v2/cases/easy_morning_s11.json --output /tmp/scooter-solution.json
python3 benchmarks_v2/benchmark.py run --solutions benchmarks_v2/results/solutions
python3 -m unittest discover -s benchmarks_v2 -p 'test_*.py' -v
```

`benchmark.py run` writes down `results/baseline.csv` with two methods for each scenario. `no_op` does not transport anything. `greedy` constructs a feasible plan using a simple greedy method and uses graph search. These are benchmarks for comparison, the global optimum is not calculated. `generate.py` reproduces the dataset. For your set use `generate.py --count 250 --output /tmp/scooter-cases` or `--seeds 101 202 303`. The manifest contains the SHA-256 hash of each input.

## Team input

| Field | Meaning |
|---|---|
| `nodes` | Graph nodes with ID. Coordinates, when available, are suitable for visualization. |
| `edges` | Directional roads with `id`, `from`, `to`, `distance_km` and `travel_minutes` by period `morning`, `daytime`, `evening`, `night`. The two directions have separate ID. |
| `stations` | Parking with `id`, `node_id`, `available` and `target`. The intersection may not have parking.. |
| `trucks` | `id`, `start_node_id`, `capacity`, `initial_load`. |
| `events` | Closures over time `at_minute` from the start of the trip and the list of closed `edge_ids`. The event is applied before any new entries onto that edge at the same minute. |
| `period`, `deadline_minutes` | graph weight key and trip completion deadline. |

If your prototype uses names from README project, the correspondences are as follows: `stations → zones`, `available → current`, `trucks → vans`, `daytime → day`. When renaming a period, change the keys in `travel_minutes`.

### How to submit a route to an evaluator

```json
{
  "routes": [
    {"truck_id": "v0", "stops": [
      {"station_id": "a", "pickup": 6},
      {"station_id": "d", "drop": 6, "edge_ids": ["A_X", "X_C", "C_D"]}
    ]}
  ]
}
```

Each van has one entry in `routes`, and its stops are listed in order. At the stop, unloading is carried out first, then loading. For a given `edge_ids` The evaluator checks the actual declared path, connectivity, entry times for each road and the absence of closures. If the field is omitted, the evaluator finds the fastest path itself, repeating the search from the next node when there is closures. The van, which has already driven onto the edge being closed, reaches the next node. To test a team's own router, pass its actual paths with `edge_ids`. Automatic mode measures stop plan with evaluator router.

### How to read results

- `makespan_minutes` — last van completion time. Trips are simulated in parallel.
- `distance_km` — the total length of all edges along which the vans drove. `vehicle_minutes` additionally shows the amount of time of the vans.
- `complete` — all stops completed, all zones reached, vans empty. `unmet_target` shows the remaining deficit. Compare kilometers and minutes after checking the completeness of the plan.
- `routes` contains visits and number of scooters, actual roads with entry and exit times, load, outstanding stops and automatic reroutes.

In the control scenario `edge_closure_detour` two vans are transporting 6 scooters. at minute 1, the closure affects X → D and the opposite direction. The first van finishes in **8 minutes** through X → C → D, second for **3 minutes**. Total distance **4,9 km**, deficit **0**. The control option without closures ends in **4 minutes** with distance **3,5 km**.
