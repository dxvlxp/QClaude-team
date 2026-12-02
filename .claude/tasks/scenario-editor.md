# Scenario editor (creating scenarios on the map)

## Goal
Create city scenarios directly on the map, app-style (Liquid Glass): point-zones, scooters now/target, vans and their starts, time of day and start time, weather, traffic, street closures. The scenario is solved by our scheduler, saved and immediately appears in the selector «City scenario» on the main map (switching without rebooting).

## What already exists (thread feature/scenario-generator, drained 435743d)
- `scenarios/generate.py` — `create(spec)` → Case JSON (`benchmarks_v2`): city (OSM-cache) or grid, `zones.source` grid/osm/manual/mixed, `scooters.total/imbalance`, `vans.count/capacity/starts`, `traffic` off/model/custom, `weather` clear/preset/forecast, `closures` (edge_ids / street name / random), mode `benchmark` → `custom_*` in `scenarios/benchmarks/`.
- `server.py`: `POST /api/scenario` (create + solve + save in `scenarios/saved/`, gitignored), `GET /api/scenario?id=`, `GET /api/scenarios`.
- `mockup/scenario.html` — simple form + field JSON + mini-map (click adds a point). Style — `scenario-tokens.css`, not Liquid Glass.
- Main card: select «City scenario» only takes `cities/scenarios/index.json` (presets LoLiTop); `switchData(city, scenario)` switches without reboot.

## Phases
1. ✅ **Editor framework in Liquid Glass**: `scenario.html` rewrite - full screen map (same background/theme/2D-3D, what's on the main page, tokens from `mockup/design/tokens.css`), left glass panel: city, name, time of day + start time, weather, traffic, vans (number, capacity). Done: the page opens, the city changes, the settings are collected spec.
2. ✅ **Zones and closures on the map**: click - new zone (pin as on the main one), drag, in the list/popup - type, scooters now, target; van start - click in “van” mode; closures - click on the street (+ minute). Done: spec s manual-points, starts and closures are collected from the map.
3. ✅ **Generate and view**: `POST /api/scenario`, on the editor's map - van routes and metrics (distance, makespan, against greedy); errors (unattainable, did not have time) in clear text; “Save” / “Open on map”».
4. ✅ **Link to the main map**: created city scenarios in select «City scenario» (along with presets), `switchData` loads them without rebooting; button Editor opens the editor with the current city; editing and deleting saved files.
5. ⏳ **Tests and documentation**: generator tests for manual-points/starts/closures, `docs/SCENARIO_GENERATOR.md`, README.

## Suggested solutions (wait for "ok"»)
- Editor only for real cities (6 cities). Synthetic mesh and custom benchmark remain in CLI and on `bench.html` — on the city map the grid looks strange (the user hid them from the map 02.12).
- Saved scenarios - in `scenarios/saved/` (locally, gitignored); presets for repo - still `mockup/build_scenarios.py`. Later you can add “export to presets”».
- Solution and verification - the same `planner.bench.solve` and evaluator; unsaved result if the plan is not complete.

## Solutions (added)
- 02.12 user: scooters up **1000**, vans up to **15** («see for yourself what is best"). In the editor: scooters 20–1000 (step 10, you can enter a number), vans 2–15, zones 3–40. **The generator still requires 2–5 vans** (`fleet()` in `scenarios/generate.py`) — raise to 15 in phase 3 and check the speed `planner.bench.solve` on 15 vans / 1000 scooters; on the main map >500 scooters may slow down (each scooter is drawn) - check.
- City graph for editor: `city_graph()` generator pulls OSMnx and complete graph OSM — under `python3 server.py` (without OSMnx) doesn't work and is too big. In phase 3 take the count from `mockup/cities/<slug>.json` → `streets` (how `build_scenarios.graph_from_map`), cut to paths between zones/starts; the names of the streets there are already in English (the closures are named).

## State (after phase 1)
- `mockup/scenario.html` rewritten (old version - in git up to ddb015c): full screen map (same STYLES, 2D/3D, satellite, theme, zoom, compass), left panel `qc-glass` on `design/tokens.css` + `design/icons.js`: City, Name, Time (period segment + start time, caption about the benchmark window), Conditions (weather Clear/Rain/Snow, switch Traffic model), Fleet (vans, Spread out / One depot), Scooters (total, imbalance), Zones (quantity so far from city parking zones), Advanced → Settings JSON (alive spec). Button «Generate and solve» off for now.
- `spec()` collects settings into generator format (`mode: "map"`, `zones.source: "osm"`, `start_clock`, `weather.preset`…). The draft is stored around the city in localStorage (`qclaude-editor-draft:<city>`).
- View and camera: main → Editor (`carryView` + `?city=`) → editor reads `qclaude-city-hop`; «Map» returns the view and camera back. Changing the city in the editor - flight.
- Phone (≤760 px): panel - sheet below above the map buttons.
- Map buttons - as on the main one (user request): 2D/3D, background, theme, **street graph** (edges `streets` + nodes `nodes` from city file, layers MapLibre, redrawing after changing style by flag `styleReady`) | −, +, compass (rotates by bearing) + scale bar on the right. On the phone - one line across the entire width, without scale. The graph is transferred between the main page and the editor (HOP `view.graph`).
- Tested in browser (1200×760 and 375×812), no errors. Not committed.

## State (after phase 2)
- Map type (2D/3D, background, topic, graph) common for main and editor: localStorage `qclaude-view`, written every time `setView`, read on boot (HOP more important). Dark theme is installed inline-script before the first rendering - no flash when entering/exiting/rebooting. The tilt of the camera when loading is adjusted to 2D/3D (3D → no less 45°).
- Tools above the map (`#tools`): Zone / Van start / Closure, hint `#hint`, Esc — off.
  - Zone: click → zone (name - nearest street in 80 px, type Residential, 5/5), `zoneMode` → "map"; pin `P` + «now/target", is dragged. In the panel: zone line (name, type, Now, Goal, difference, ×), «Copy city zones» (15 city zones with their numbers), «Balance goals» (goals = amount "now»), «Clear». Scooters = amount "now», imbalance hidden.
  - Van start: click → start, `starts` → "map", number of vans = number of starts (2–15), chips with ×.
  - Closure: click on a named street (24 px) → `{street, at}`; red line along all sections of the street; start minute 0…window−5, step 5.
- `spec()`: `zones.source: "manual"` + points (lat/lon/name/type/current/target), `vans.starts` list lat/lon, `closures: [{street, at_minute}]`. `problems()` — what's stopping you from solving (≥2 zones, sum of goals = the amount of scooters, ≥2 start) → status line.
- A draft around the city stores all this (`structuredClone(DEFAULTS)` — lists are not general).
- Tested in browser 1200×760 and 375×812. Generator spec haven’t run it yet (phase 3). Not committed.

## State (after phase 3)
- Phase 2 launched (623ab8b).
- **City graph without OSMnx:** `scenarios/generate.py` → `city_graph(city)` builds a graph from `mockup/cities/<city>.json` → `streets`. The ends of street pieces are nodes (intersections), each piece is a road in both directions, speed according to class (48/34/24 km/h). Only the largest connected part is taken. Shape of every road (`report["shape"]`) goes to `server.view(..., shape=)`, so the routes on the map follow the streets (`along()` displays time and meters by points). Old bootloader OSM deleted.
- **Limits:** course (`benchmarks_v2`, don't touch) allows 150–200 scooters and 2–5 vans. Mode "map" (editor) — 1–1000 scooters and 2–15 vans: `validate_editor()` (checking the course on a “cut down” copy + your limits). `generate.solve(case)` substitutes for the duration of the decision `validate_case` from the evaluator and greedy through ContextVar — only for this thread and only for not-"custom" cases; the course and benchmark are checked as before. Mode "benchmark" — still course rules.
- **Closures:** minute 0 — roads are simply removed from the case (the course takes a minute > 0); re-closure of the same street is skipped. Errors in text: «Closures cut off <zone / van N start>. Reopen a street next to them», «No road named 'X' on the map», «The vans cannot finish within N minutes. Add vans, …» (server catches `deadline exceeded` evaluator).
- **Server** `POST /api/scenario`: `scenarios.solve`, with an incomplete plan 422 with text.
- **Editor:** button «Generate and solve» active when `problems()` empty; during the decision - an animated button and status. Summary: km, time of all vans/window, vs greedy (−N%), vans with km and number of stops, «Saved as <id> · N scooters moved · solved in X s». On the map there are colored routes along the vans (color by number), points of zones and starts selected by the generator. After changing the settings, the result turns pale: «Settings changed — generate again». The windows of time are now real (180/420/300/540 min), `start_clock` goes away in a row "HH:MM".
- **Measurements:** Almetyevsk 8 zones / 3 van — 0.4 s; Kazan 15 / 7 / 300 — ~3 s; Kazan 40 zones / 15 vans / 1000 scooters — ~14 from locally, ~25 with via server, full plan, −19% to greedy.
- Tests: `scenarios.test_generate` (+2: editor limits and street graph; manual points / starts / closures) — OK; planner and benchmarks_v2 — OK.
- Not committed.

## Clear errors + saving the user scenario (after the phase 3)
- User scenario «Works on roads» (Kazan, 18 zones, 10 vans, 30 closures) copied to `scenarios/library/` (tracked git; `scenarios/saved/` — no). Test `test_saved_library_scenarios_still_build` checks that everything is out library gathers and decides. Draft in localStorage (`qclaude-editor-draft:kazan`) don't touch.
- `ScenarioError(title, detail, hint, focus)` in the generator (successor ValueError): focus = {points: [[lon,lat]], streets: [names]}. The server gives `{"error", "problem": payload}`.
  - cut off zones/starts: `stranded()` (the reference point is the largest group, not the first) + `cut_off_error()`: «Zone “X” is cut off by closures», what are the closed streets around and from what minute, what to do;
  - don't have time: `deadline_error()` — how many scooters are not in place, how many trip 10, how much for a van;
  - two zones at one intersection, there is no street with that name, too many zones for the city («The city has only 15 parking spots»), scooter/van limits.
- Editor: problem card above the button (title, why, what to do, «Show on the map»): flies up, lights the streets in orange and the location with a red ring, selects a zone from the list. Problems found in the browser (goals do not match, few zones/starts) are in the same card. The auto zone counter is limited to the number of parking zones in the city.
- Tests: 14 OK. Not committed (phase 3 + this is).

## State (after phase 4)
- Phase 3 + understandable errors + library launched (d106ae0).
- **Server:** `LIBRARY = scenarios/library` (in git) next to `SAVED` (locally). Near the case are `<id>.spec.json` (settings) and `<id>.map.json` (ready-made map data, written when making a decision; for library — counted upon opening). `scenario_files()` lets them through.
  - `GET /api/city-scenarios?city=` — saved city scenarios (saved, then library; identical id — taken saved).
  - `GET /api/scenario-map?id=` — map data in city file format (`map_data`: `view(..., shape=)` + `scenario {name, id, weather}` + `city`; streets closed from minute 0, added to `closures` according to the shape of the streets).
  - `GET /api/scenario?id=` — `{id, source, spec, map}` for the editor. `DELETE /api/scenario?id=` — only `scenarios/saved` (library — 403).
  - `solved()` decides through `scenarios.solve`; relaxed limits only for cases with `city` and without `custom` (at the course cases `city` no). `city_graph` cached (`lru_cache`), `road_shapes(case)` — street shapes for saved cases. Vans in `view` go in natural order (v2 before v10).
- **Home:** in select «City scenario» group «Your scenarios»; the block is visible for any city (previously only with presets). Open without reboot (`switchData`). Pieces of one closed street are assembled into one closures (`prepData`): one icon, one line per Incidents and log. Button Editor opens for his scenario `scenario.html?edit=<id>`.
- **Editor:** block «Saved scenarios» (Edit — loads settings via `fromSpec()` and shows the saved solution; Map — opens on the main page; × — deletes with confirmation, only saved). After the decision — «Open on map». `?edit=<id>` opens immediately.
- Verified: «Works on roads» opens on the main page (10 vans, 30 closures) and in the entire editor (18 zones, 10 starts, 30 closures, result without «stale»); Munir Concert and the demos are not broken; create/list/delete via API. Tests 14 OK. Not committed.

## Next step
Phase 5: documentation (`docs/SCENARIO_GENERATOR.md` — street graph, editor limits, API, library), README; if desired, test the server for `/api/city-scenarios` and removal.
