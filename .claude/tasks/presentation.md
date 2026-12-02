# Presentation for defense (HTML)

## Goal
Presentation at 10 minutes to defense 03.12. Rent as `TeamName.pdf` in Moodle, inside link to GitLab. We do in HTML in application style (design system `mockup/design/`: Liquid Glass, tokens.css, icons.js), then upload to PDF.

## What does the technical specification require? (HACKATHON.md) and how much does it cost
| What | Point |
|---|---|
| benchmark demonstration | 3% |
| Explanation of methodology and algorithms | 2% |
| Personal contribution (responsibilities and actual contribution of each person, including lack of participation) | 2% |
| Presentation quality | 1% |
| Pros and cons | 1% |
| Improvement plans | 1% |
| Bonus: extra functionality on topic | +1% |
Required: benchmark results, a separate slide about someone else’s functionality, a link to GitLab. On defense - a live demo with a road closure and a new route.

## Requirements from course slides (21–23, sent 02.12)
- Required functionality: (1) which zones each van visits and how much to take/unload - all imbalances are eliminated, total distance is minimal, capacity is not exceeded; (2) for each van, the optimal order of zones and the path along the graph, taking into account traffic jams; (3) During a trip there is a road blockage - the system quickly reschedules.
- Expected results for each benchmark: distribution plan (van → zones), route sheet for each van (order of zones, paths, travel time), metrics 1 — makespan, metric 2 — total distance; real-time closures; results in presentation; show simulation.
- Simplification: only everyday life, automatic charging, no other cars, no weather or winter, simplified map, no competitors or breakdowns. “You can refuse simplifications for the sake of additional ones. functionality" - that’s what we did: a real map of Kazan, weather (visual), scenario editor.

## Teammates deck (Eight-Vans-Across-Kazan.pptx, 10 slides, English.)
Title «Eight Vans Across Kazan» · Who built what (stubs) · Where are scooters needed · How QClaude chooses stops and roads · Simulation trace (hard_daytime_s100) · Live replanning (0→1→2, closing on 100 s) · 1000 cases (old numbers 52,64 / 67,5) · Pros & Cons · Future work · Shared tools (plugs). Screenshots are our map of Kazan. We take their structure and wording, update the numbers, and design it as our product.

## Slide plan., ~14, 10 minutes)
1. Title — QClaude, «Eight vans across Kazan», background is our map; link to GitLab.
2. The task — surplus/shortage, vans by 10, term, closures; two metrics (by Required functionality).
3. Simplifications we kept and the ones we broke (real map, weather, editor).
4. Benchmark — benchmarks_v2: 1000 scenarios, evaluator, two table rules.
5. Pipeline — greedy → annealing → ruin & recreate → paths taking into account closing time → official evaluator.
6. Allocation & route sheet — example of one hard-scenario: van → zones, ± scooters, paths and times (from bench.html).
7. Roads, traffic & closures — shortest route by km, `travel_minutes[period]`, entry only before closing; ⟳ log.
8. Live replanning — closure during the trip, detour (replan.py + website: «Fermskoye Highway closed, V1 rerouted +4,2 km»).
9. Results — table vs greedy (km and makespan, easy/medium/hard), 991/991 shorter than greedy, 9 control = optimum/standard.
10. How we improved it — v0 → v1 → v2 (hard 52,64 → 49,41 → 48,60), schedule.
11. Live demo — course visualizer + our website (what we will show).
12. Extra functionality (bonus) — map of Kazan, scenario editor on city streets, weather/traffic.
13. Pros & Cons.
14. Future work.
15. Team — who did what. 16. Shared tools & source (benchmarks_v2, vizualizator.html, uniform rules; GitLab).

## Required from the user
- Team name, members, roles and actual contributions of each.
- Link to GitLab (no mirror yet).
- Slide language.

## Solutions
- 02.12: HTML in the style of our product (Liquid Glass, mockup/design), and not PowerPoint teammates; language - English, like the deck of teammates and the website; the structure and wording are from their deck, the numbers are fresh (v2).

## Condition
- Phase 1 ✅ (02.12): `mockup/slides/index.html` — frame (one slide per screen, ←/→/space, `#N` in the address, `f` — full screen, print = pages 1280×720) + slides 1–4 (title, task, simplifications, benchmark). Style — `mockup/design/tokens.css` + `icons.js`, dark theme.
- Pictures: `mockup/slides/img/` (`map-clean-3d.jpg` — title, `map-clean.jpg` — blurred background, `app-mid.jpg`, `map-sat-dark.jpg` — application with panels). Shoot: Playwright, `localStorage['qclaude-view']={dim,base:'sat',theme:'dark',graph:'off'}`, pause + `#scrub`=450, hide `#side,#right,#controls,#mapbar,…`.
- 02.12: the user decided — **only HTML, in PDF we don't unload**. (B `@media print` thick tinted glass remains in case of printing from a browser: backdrop-filter doesn't work in print.)
- Stubs: link GitLab (`data-ph`), team names.

## Next step
Agree on the style of the first 4 slides with the user, then phase 2: slides 5–10 (algorithm, route sheet, closures, results, versions).
