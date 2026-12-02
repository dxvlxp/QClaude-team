# Finalization according to specifications: real-time closures, distribution plan, application

## Goal
Close the gaps between the code and technical specifications (Week 14 Lecture Slides, slides 19–25), the main thing is the benchmark section (demo on the benchmark = 3%):
- slide 23 n.3 and 24: road closure **during the trip** → quick replanning;
- slide 24 n.1: distribution plan (van → zones) for each benchmark;
- slide 22–23: in the appendix there is a plan using our algorithm, a scenario within the technical specifications (150–200 scooters, 2–5 vans), traffic affect the plan.

## Reconciliation with technical specifications (02.12)
| Requirement | benchmark | Application |
|---|---|---|
| 1. Distribution (imbalance, min. distance, capacity) | ✅ | ✅ saved scenario; ⚠️ default demo - mock plan networkx |
| 2. Traffic graph route | ✅ (time by period) | ⚠️ plug slots are only repainted |
| 3. Road closures during a trip → reschedule | ⚠️ only known in advance | ❌ prepared, cannot be clicked |
| Van → zone distribution plan | ⚠️ only inside route sheets | — |
| Route sheet, metrics 1 and 2, simulation | ✅ | ✅ |
| 150–200 scooters, 2–5 vans | ✅ | ⚠️ demo 500 / 8 |
Course algorithms (slide 20): SA, A*, Dijkstra — yes; ruin & recreate (LNS) — move inside SA, on defense and serve it like that.

## Phases
| # | Phase | Done when | Status |
|---|---|---|---|
| 1 | **API replanning** | `POST /api/replan`: Case + current solution + minute t + blocked edges → condition of vans in t (node/edge, loading, remaining stops) → new paths (and order of remaining stops) bypassing, taking into account already known closures; answer: glued route (up to t — as it was, after - new), log ⟳, before/after metrics. Check: your player + evaluator on the “remainder”; tests (control edge_*, random hard with an closures in the van's path) | ✅ |
| 2 | **benchmark page** | click on the road during playback → closures from the current minute → call API → detour on the diagram, ⟳, log entry, “was → became” metrics; summary "distribution plan" (van → zones, ±scooters, order). Tested in browser | ✅ |
| 3 | **Appendix: our algorithm and scenario according to technical specifications** | default demo of Kazan is solved by our solver (not mocked networkx); scenario of Kazan within the framework of technical specifications (150–200 scooters, 2–5 vans) in the list of scenarios | ✅ |
| 4 | **Application: click closures** | click on the street on the map during playback → closures → same API → detour, toast, log, distance tiles and makespan | ✅ |
| 5 | **Addendum: traffic affect the plan** | switching slot (morning/day/evening/night) recalculates the plan; it's clear that makespan and the routes change | ✅ |
| 6 | Documents and verification | README / PROJECT.md / planner README describe the replanning; all tests; full run in browser | ✅ |

After - “the state of scooters in terms of” (see. scooter-rebalancing.md, «Postponed»).

## Solutions
- benchmark tables do not change: replanning is a function of the prototype and demo, the official run remains static (as required by the general rules).
- One API replanning for the benchmark page and for the map (city scenarios are already in the format Case benchmarks_v2).

## Condition
- Phase 1 ✅ (02.12). `planner/live.py`: `replan(case, solution, minute, edge_ids)` — condition of vans per minute t according to the official loss (the van on the road reaches it to the end), the closure is added as an event to Case, remaining stops - new order (descent move/swap, van capacity) and tracks `Net.leg`; two options are collected (with the new order and with the old one), and the best one accepted by the evaluator is taken. Answer: `case` (with a new event), `solution`, `ours` (evaluator's loss), `before`/`after`, `reroutes` (log for visualizer + field `reordered`), `minute`, `closed_edge_ids`.
- `server.py`: `POST /api/replan` `{case_id | case, solution?, minute, edge_ids}`; without solution our plan is taken (cache `solved`). Errors — 400 with clear text («Unknown road», «cannot reach … no open road leads there in time», «All vans have finished»). replanning ~16 ms per hard (the first call is still decided by the scenario, ~9 s).
- Check: 37/40 random medium/hard with an closures on the way — complete, closed roads are not used (3 «errors" - test artifact: minute ≈ 0, entry before closing); on average +1,2 km. `planner/test_live.py` — 6 tests; all tests planner pass (16).
- Phase 2 ✅ (02.12). `mockup/bench.html`: Every road has a transparent target line (`.hit`, both sides); click → `closeRoad` → `POST /api/replan` s `R.case`/`R.solution` (closures accumulate), minute = current `T`; the answer replaces `R.case/solution/ours`, `render(true)` saves time, playback continues. Card «Live re-planning»: hint, «planned → now» (km, makespan), log for each closures (who goes around/changes order, metrics, ms), «Reset to the original plan», unloading case + solution + reroute log (for vizualizator.html). On the diagram ⟳ at the junction where the van received a new track. Card «Allocation plan»: van → stations in order with +/−, total picked up/unloaded, km, time. The mobile card order has been corrected. Tested in browser (hard_evening_s72: two closures in a row, a real mouse click, a click after the end of the plan - a clear hint), no errors in the console.
- Phases 1–2 committed: 14e387a (without pushing).
- Phase 3 ✅ (02.12). City presets (`mockup/build_scenarios.py`) and so were decided by our solver; was only on the mock plan «Default city demo» (`cities/<city>.json`, build_city.py). Preset added `kazan-night` «Night rebalancing · 180 scooters, 4 vans»: 20 real zones of Kazan from kazan.json, 180 scooters (targets = 180), transport 103, 4 van, night; passes `validate_case` course; our plan — 182,7 km, complete. In the manifest `cities/scenarios/index.json` he has `"default": true`; `index.html`: without `?scenario` The default city preset opens (`DEFAULT_SC`), old demo - item «Illustrative demo · 500 scooters (mock plan)» (`?scenario=demo`). For cities without default, everything is as it was. `build_scenarios.py` can be launched by id: `python3 -B -m mockup.build_scenarios kazan-night` (other files are not affected). Zone 49 (quotes in the name → double escape) is replaced by 34 «Garden Ermitazh». Tested in the browser: loading, switching default ↔ demo ↔ another city, playing.
- Phase 3 committed: 72bd5f2 (without pushing).
- Phase 4 ✅ (02.12). `POST /api/replan-map {source: {kind: preset|scenario|case, id}, closures: [{minute, street}]}` (`server.map_replan`): without state - each time from the original plan, closuresping in turn through `live.replan`; `street` = line index in `D.streets` (order `view()` = a couple of ribs are ok Case, `street_edges`); the answer is complete map-data + `live` {closures [{t, name, vans, before, after}], planned, now, ms}. Presets: `build_scenarios.py` writes `<id>.case.json` (Case + solution), server reads (`preset_case`). Editor scenario and `?case=` — from `solved()`. Editor limits — `scenarios.limits_for(case)` (context, he uses it `solve`). Map (`index.html`): click on the street (`streets` layer) → `closeStreet` → `replanLive`; replaces `D`, time is saved; toast with the result and Undo (removes the last closures, at zero - the original data `LIVE_BASE`); log and Incidents: «closed by you · V1 detours …»; hint in the street tooltip. Changing the city/scenario resets the closures. Illustrative demo and downloaded file - not rescheduled (toast explains).
- Acceleration: `Net(case, sources=…)` builds lines of shortest paths only from the necessary nodes (stations, starts; in live — still current van components). The solver results are the same (tested on 5 scenarios with ours.csv), on the graph of Kazan 17 s → fraction of a second.
- Preset graph: for each pair of stations - the shortest path + the second, without the roads of the first (otherwise almost any closures would cut off the station). kazan-night rebuilt: 6095 nodes, 173,3 km (was 182,7). Note: the plan is uneven — V1 ~163 min, V2/V3 ~15 min (solver minimizes km, makespan — tiebreaker only; requirements: metric 2 home).
- Closing the only entrance to the zone → 400 «V1 cannot reach Tonnel … (the closed road may be the only way in)», past closures remain.
- Verified: 12/12 random blockages on van tracks in kazan-night (≈0,35 c), two in a row, editor scenario kazan-works-on-roads (45 ms), a real mouse click on the street and on Undo; tests planner + scenarios: 23 passed.
- Phase 4 committed: ee2e4f7 (without pushing).
- Phase 5 ✅ (02.12). Slot buttons (Morning/Day/Evening/Night) in the application on the scenario of our solver (preset, editor scenario, `?case=`) → `replanLive(LIVE, period)` → `/api/replan-map` s `period`: the server takes Case s `period` = slot, `deadline_minutes = min(yours, WINDOWS[period])` (the course does not let the deadline out of the window), without `start_seconds` (hours - the beginning of the period) and a plan for it (`solved_for`, lru): at the preset - in advance (`case.json` → `solutions` on all 4 periods, considers `build_scenarios.py`), otherwise — `scenarios.solve` on the fly (editor scenario ~1,7 c). Closures made by clicking are saved and overlaid on a new plan; Undo works in the selected period; return to your period - initial data. Toast «Plan for morning traffic: 173.3 → 185.1 km, makespan 163 → 138 min, clock starts at 07:00»; signature under the switch. Illustrative demo - as before (only repainted).
- kazan-night by periods: night 173,3 km / 162,8 min; morning 185,1 / 138,5; day 173,3 / 204,0; evening 183,3 / 242,7.
- `bench.solve`: if greedy the course does not meet the deadline (there is no such thing in the course, in the city in the morning - yes), annealing starts from the same stops, greedy marked `complete: False` s `error`; the course results do not change (tests, verification with ours.csv in phase 4).
- Tested in browser (real click on Morning; morning → closures → evening with closures → Undo → night), tests planner + scenarios: 23 passed.
- Phase 5 committed: e7dfb39 (without pushing).
- Phase 6 ✅ (02.12). At the user's request - a full description of the algorithm: new `docs/ALGORITHM.md` (17 sections: task, scheme, graph and paths, recording the plan and why it is always valid, greedy, annealing with table of moves and beats, ruin & recreate, edge_ids and choosing the best, log ⟳, live replanning, map/presets/traffic, parameters and selection, results v0→v2, time, course algorithms, restrictions, code map). Comments: hat and doc thong `planner/bench.py` (Net, Problem and methods, normalize/feasible/zero_ends, anneal with fractions of moves, solve), `planner/live.py` (what is not being done and why, `_build`). Updated README.md (link to ALGORITHM.md, new opportunities), docs/PROJECT.md (diagram, API, §5.1 — current T0/T1 2,0→0,02, hard 250 000, ruin & recreate; §5.3 presets; §5.4 replanning; §7 website; tests; assumptions; "what's next»), planner/README.md (Live re-planning, map, remaining work), mockup/README.md (our default solver, presets, checklist with closures and plugs). Links in documents have been checked (only the old one is broken PDF slides - it's not in the repo).
- Check: pytest planner/ scenarios/ — 23 passed; benchmarks_v2 test_benchmark — OK; browser: bench.html (closures, 20 ms, distribution plan), map (kazan-night, closures, morning) - no errors.
- Not committed (phase 6): docs/ALGORITHM.md (new), README.md, docs/PROJECT.md, planner/README.md, mockup/README.md, planner/bench.py, planner/live.py, this file.

## Next step
All phases tz-fixes ✅. Next (by user decision): push; balance of vans in kazan-night (weight mode makespan); «condition of scooters in terms of» (scooter-rebalancing.md, «Postponed"); transfer of stops between vans during replanning.
