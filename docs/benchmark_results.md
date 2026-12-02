# Results on benchmarks_v2 (02.12.2026)

Our solver `planner/bench.py` against greedy from `benchmarks_v2/benchmark.py` at all 1000 scenarios (331 easy, 330 medium, 330 hard, 9 control). Each solution is verified by an official evaluator. Average for complete solutions. First complete, then `distance_km`, then `makespan_minutes`. We do not mix tables (docs/uniform_rules_for_everyone.txt).

Table 1 — complete solutions (explicit edge_ids)

| complexity | method | complete | mean km | mean makespan, min | errors |
|---|---|---|---|---|---|
| easy | greedy | 331/331 | 18.39 | 25.0 | 0 |
| easy | ours | 331/331 | 8.24 | 15.1 | 0 |
| medium | greedy | 330/330 | 71.80 | 61.8 | 0 |
| medium | ours | 330/330 | 21.57 | 32.6 | 0 |
| hard | greedy | 330/330 | 216.46 | 112.1 | 0 |
| hard | ours | 330/330 | 48.60 | 62.6 | 0 |
| edge | greedy | 9/9 | 2.96 | 5.3 | 0 |
| edge | ours | 9/9 | 2.80 | 5.8 | 0 |

Table 2 — stop plans only (evaluator router)

| complexity | method | complete | mean km | mean makespan, min | errors |
|---|---|---|---|---|---|
| easy | greedy | 331/331 | 18.39 | 25.0 | 0 |
| easy | ours | 331/331 | 8.32 | 15.1 | 0 |
| medium | greedy | 330/330 | 71.80 | 61.8 | 0 |
| medium | ours | 330/330 | 21.64 | 32.5 | 0 |
| hard | greedy | 330/330 | 216.46 | 112.1 | 0 |
| hard | ours | 330/330 | 48.75 | 62.4 | 0 |
| edge | greedy | 9/9 | 2.96 | 5.3 | 0 |
| edge | ours | 9/9 | 2.96 | 5.3 | 0 |

Per-case comparison (`edge_ids`): 992 shorter than greedy, 8 tied, and 0 longer out of 1.000.

Solution time per scenario (8 processes in parallel, median): easy ~0.4 s, medium ~4.2 s, hard ~11.6 s.

Solver version history (average km, edge_ids; easy / medium / hard):

| version | what has changed | easy | medium | hard |
|---|---|---|---|---|
| v0 | annealing, temperature 0.4 → 0.002 km | 8.27 | 22.26 | 52.64 |
| v1 | temperature 2.0 → 0.02 km, ruin & recreate by trip | 8.24 | 21.74 | 49.41 |
| v2 | ruin & recreate both by trip and by individual “pick up → dropped off” pairs, share 2% | 8.24 | 21.57 | 48.60 |

Compared with v0, v2 is shorter in 326 of 330 hard cases (longer in 4) and in 255 of 330 medium cases (longer in 25).

Reproduce: `python3 -m planner.bench run --out results/ours.csv --solutions results/solutions_ours`, then `python3 -m planner.bench summary results/ours.csv`.

greedy — basic heuristics; comparison shows improvement relative to it, but does not prove optimality.
