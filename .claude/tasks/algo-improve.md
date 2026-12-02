# Improvement of the benchmark algorithm (planner/bench.py)

## Goal
Reduce average distance by medium and hard at complete 1000/1000, within a reasonable time (now ~8 from to hard-scenario). Verification - official evaluator, tables as before (edge_ids and evaluator_router).

## Starting point (02.12)
- hard 52,64 km / medium 22,26 / easy 8,27 (edge_ids). Shorter than greedy in all 991 regular scenarios.
- ×4 iterations for 8 hard → −3,5% km: annealing does not converge, there is a reserve.
- Weaknesses: starting with greedy (on hard it is four times longer); temperature in absolute km (0,4 → 0,002), does not depend on scale; 4 restarts are independent, do not continue the best; there are no moves to “tear out part of the plan and insert it again”; no final finishing touches.

## Phases
| # | Phase | Done when | Status |
|---|---|---|---|
| 1 | Measuring stand + cheap settings | `planner/tune.py` (sample 20 easy + 20 medium + 30 hard, seed 2026); temperature is selected | ✅ |
| 2 | New moves | ruin & recreate inside annealing (medium/hard); sample: medium 22,24 → 21,97, hard 51,98 → 50,55 km; tests pass | ✅ |
| 3 | Full run and documents | 1000/1000 complete; easy 8,27 → 8,24, medium 22,26 → 21,74, hard 52,64 → 49,41 km (−6,1%), makespan hard 67,5 → 63,3; tables updated | ✅ |

## Solutions
- 02.12, phase 1: annealing temperature T0/T1 = 2,0/0,02 km (was 0,4/0,002). Sampling: easy 7,88 → 7,78, medium 22,67 → 22,24, hard 53,63 → 51,98 km (−3%), same time. There is no point in scaling by the length of the road: the average road ~0,85 km at all levels. Chain of restarts (`chain=True`) — within noise limits, off by default. Noise between the seeds hard ≈ ±0,3 km: differences less than this are not considered a gain.
- 02.12, phase 2: move ruin & recreate — we cut out entire trip (from empty van to empty) where there is one of 1–4 nearest stations, re-pair loading and unloading by distance, insert each pair into the cheapest permissible place (`best_pair_insert`, triangle inequality clipping, 0,3 ms/stroke). Shares: hard 1% at 250 thousand iterations (was 400 thousand.), medium 0,5%, easy 0 (doesn't help there). On two seeds: hard 52,24 → 50,24 (−3,8%), medium 22,34 → 22,14, time for hard ~10–12 with (was ~8). Descent R&R after annealing (`polish`) gives almost nothing - turned off (POLISH = 0). Inside annealing more 2% — too slow.
- Noise: even an extra call random changes the entire annealing path; between seeds easy ±0,1, medium ±0,15, hard ±0,3 km. Compare options on two seeds.
- We only change `planner/bench.py`; do not touch the evaluator and scenario.
- We accept the change only if the average km in the sample is lower and the time is lower hard no more ~2× from current.

## Condition
- `planner/bench.py`: parameters `t0`, `t1`, `restarts`, `chain`, `rr`, `polish` at `solve()` (`iters` and `rr` can be set by dictionary according to complexity); constants `T0, T1, RR, POLISH`, `ITERS["hard"] = 250000`. New features `trips`, `best_pair_insert`, `ruin_recreate`, `descend`. Tests bench + planner pass.
- `planner/tune.py`: stand, `python3 -m planner.tune '{}' '{"t0": 1.0}'` (~1–1,5 min per option, 8 processes).
- Log ⟳ (previous task) and all this is not committed. Full run 1000 Haven't done anything with the new temperature yet (results/ours.csv — with the old one).

## Full run summary (02.12)
- 1000/1000 complete, 0 errors. Against the old version according to scenarios: hard shorter in 311 / equals 0 / longer 19; medium 220 / 63 / 47; easy 27 / 296 / 8.
- Old results — `results/ours_v0.csv` (not in git, for verification). The reconciliation script was in a temporary folder; logic: average in complexity + counting “shorter/equal/longer” by `case_id`.
- Run run through `nohup … &` — background session tasks are terminated when the application is closed.

## Circle 2 (02.12 night) — v2
- Stock: ×10 iterations for 8 hard gives −4,2% km (50,52 → 48,42) — the search does not match, there is room for improvement.
- New mode ruin: `pair` — FIFO-decomposition of the route into pairs “picked up → dropped off”» (`route_pairs`), we remove only pairs from selected stations; the rest of the route is acceptable (the load between the removed loading and unloading only drops). `RR_MODE = "mix"`: half moves in trip, half in pairs. Share 2% on medium and hard. Station validity and balance test.
- Options on two seeds (sample): trip 1%/0,5% → hard 50,24, medium 22,14; mix 2%/2% → hard 49,74, medium 21,82; mix 4% on hard → 49,41, but ~20 with for the scenario (did not take).
- Full run v2: 1000/1000, 0 errors. Average km easy 8,24 / medium 21,57 / hard 48,60; to v1: medium −0,8%, hard −1,6%; to v0: medium −3,1%, hard −7,7% (hard in short v0 in 326 from 330). Median time hard 11,6 s, medium 4,2 s.
- Version results: `results/ours_v0.csv`, `ours_v1.csv`, `ours_v2.csv` (not in git).

## Next step
Possible laps: speed up (Python-insertion cycle is the main expense), then raise the share R&R up to 4% without time growth (in the sample this is still −0,7% hard); or limit the insertion to positions closest to the pair. Full run - through `nohup`, checking with everyone `ours_v*.csv`.
