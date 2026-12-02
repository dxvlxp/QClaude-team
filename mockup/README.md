# Layout: rebalancing scooters in Kazan

Interactive map showing how vans deliver scooters to zones.

- **Our solver scenario.** Kazan opens the preset by default `kazan-night` (180 scooters, 20 zones, 4 vans), solved by `planner/bench.py`. Other presets (`build_scenarios.py`) and editor scenario are solved by the same solver. They work by blocking the street with a click (the vans are rescheduled) and the traffic jam switch “morning / afternoon / evening / night” (the plan is recomputed). Needed `python3 server.py`.
- **Illustrative demo** («Illustrative demo · 500 scooters (mock plan)», `?scenario=demo`, `build_data.py` / `build_city.py`): the scale of the city, the plan is simple greedy on Dijkstra from networkx, not our solver.

How the algorithm works — [docs/ALGORITHM.md](../docs/ALGORITHM.md).

Folder Contents:

| File | What is this |
|---|---|
| `index.html` | full page: map (deck.gl + MapLibre), panels, animation. No assembly |
| `data.json` | ready-made data for the map (street graph, zones, van routes, accidents). It's in the repo, so you can view the layout without Python-dependencies |
| `build_data.py` | script that rebuilds `data.json` from OpenStreetMap |
| `weather.py` | a script that downloads an hourly forecast using a grid of points over the city in `weather.json` |
| `weather.json` | forecast for 48 hours: 35 points (7×5, step ~6–7 km), precipitation, type, temperature, wind |

## Quick launch (only view)

Needed Python 3 and the Internet (the map background and libraries are loaded from CDN). From the repository root:

```bash
python3 server.py
```

Open http://localhost:8765 in Chrome, Safari or Firefox. `server.py` distributes this folder and solves benchmark scenarios.
You can just look at the demo plan without a solver: `python3 -m http.server 8765 --directory mockup`.

## Cities

The map shows the city selected in the selection in the header (address `?city=<slug>`). Collects city data `build_city.py` from OpenStreetMap:

```bash
.venv/bin/python mockup/build_city.py kazan
```

- parking - real points OSM (stations and stops, universities, shopping centers and shops, parks and theaters, schools and neighborhoods as residential), thinned out by distance;
- districts - administrative boundaries OSM, if there is, otherwise cardinal directions from the center; district boundaries (`district_shapes`) are written in JSON cities: OSM-polygons or sectors cut along the city boundary. Add to already assembled cities without reassembly: `.venv/bin/python mockup/build_city.py shapes all`;
- scale limited for page speed: Kazan 500 scooters, ~60 zones, 8 vans; landmark — Whoosh ~4,9 thousand scooters and ~1,4 thousand parking zones in Kazan (2025), we show a slice;
- result — `cities/<slug>.json` and list `cities/index.json`; «Kazan · scale of technical specifications" - the same `data.json` (155 scooters, 5 vans);
- city weather — `.venv/bin/python mockup/weather.py <slug>` (or `all`) → `cities/<slug>.weather.json`, frame by zones and routes with a margin ~3 km; the page takes the frame from the forecast file.

| City | slug | Scooters | Zone | Vans |
|---|---|---|---|---|
| Kazan | `kazan` | 500 | 59 | 8 |
| Yoshkar-Ola | `yoshkar-ola` | 170 | 22 | 4 |
| Nizhnekamsk | `nizhnekamsk` | 150 | 20 | 3 |
| Almetyevsk | `almetyevsk` | 110 | 15 | 3 |
| Yelabuga | `elabuga` | 70 | 10 | 2 |
| Baltasi | `baltasi` | 30 | 5 | 2 |

Small towns - not strictly by population (otherwise in Baltasy there would be 3 scooter): scale - assumption for demo.
“Transport” numbers after assembly: Kazan 168, Yoshkar-Ola 63, Nizhnekamsk 48, Almetyevsk 34, Yelabuga 21, Baltasi 7.

**Map panels.** Plan player - on top (pause, slider, speed, first). From below: 2D / 3D, diagram / satellite, light / dark theme, street graph, then − / +, compass (north up; repeated click removes the slope) and scale with text.
Van - one label: license plate, car, scooters in the back; a leg with a dot shows where the van is on the road.
Clicking on an area (in the list or on a group on the map) or on a zone flies to it and draws a border **only this area** (line + light fill); choosing a van removes the outline.
Precipitation zones - a thin blue (rain) or light blue (snow) line along the border and a transparent fill. Scale is a separate bar to the right of the button panel. Button 2D/3D monitors the tilt of the map (tilt with the touchpad → 3D, slope to zero → 2D) and shows the current mode: in 3D on it «3D» and it is highlighted as pressed, pressing returns 2D.

## Two sections of the site

**benchmark — http://localhost:8765/bench.html** (`bench.html`). Just what you need for the benchmark:

- selecting a scenario from `benchmarks_v2/cases` or upload your Case JSON; address `bench.html?case=<id>` opens immediately;
- scenario input data (graph, stations, vans, closures, deadline);
- our result against greedy according to the evaluator's metrics: complete, distance, makespan, time of vans, changing lanes; button **Solution JSON ↓**;
- graph diagram: stations (now/target, color - excess/deficit/normal), van routes, closures by minute; time slider and playback;
- route sheets for each van: order of stops, pick up/unload, arrival, time and km of the section, loading, route `edge_ids` (hovering highlights an area on the diagram);
- total for the entire set of `results/ours.csv`: both tables (with `edge_ids` and evaluator router) and the score “shorter / equal / longer greedy»;
- **distribution plan**: van → zones in order with +/− scooters;
- **closures during trip**: pause, click on the road on the diagram - it is closed from now on, the vans are re-planned; card «Live re-planning» (was → became, log, reset, unload for visualizer).

API servers: `GET /api/bench?case=<id>`, `POST /api/bench` (Case JSON), `GET /api/summary`, `POST /api/replan`, `POST /api/replan-map`.

**Kazan map — http://localhost:8765** (`index.html`). Whole layout: city, traffic, weather, scooters, van tracking.
The benchmark link leads to `bench.html`; from the benchmark page you can open the same scenario on the map of Kazan (`index.html?case=<id>`): the graph is drawn over the city, stations - zones by type.

## City presets (our solver)

```bash
python3 -B -m mockup.build_scenarios kazan-night
```

Rebuilds one preset (without arguments - all): street graph `cities/<city>.json` (shortest and alternate routes between stations), plan `bench.solve` for everything 4 time of day → `cities/scenarios/<id>.json` (map) and `<id>.case.json` (Case and plans, the server will reschedule from them). Kazan preset is checked by default `"default": true` in `cities/scenarios/index.json`. About a minute per `kazan-night`.

## Reassemble data

Necessary if you change zones, vans, traffic or the plan itself in `build_data.py`.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install osmnx==2.2.0 networkx
```

```bash
.venv/bin/python mockup/build_data.py
```

- The first launch downloads the road graph for the entire Kazan from OSM, this is 1–3 minutes. Then the graph is taken from the cache `mockup/.cache/` (in git misses).
- At the end, the script prints the size of the graph and metrics. Guideline based on current data: approx. `nodes=7804 edges=19103`, makespan about 2436 s, distance approx. 90,6 km, 155 scooters, transported 51.
- After rebuilding, refresh the page in your browser.

## Update weather

The forecast is taken according to the grid 7×5 points over Kazan (step ~6–7 km) per 48 hours ahead. From it, the page draws rain and snow zones.

```bash
.venv/bin/python mockup/weather.py
```

- Data from [Open-Meteo](https://open-meteo.com): free, without a key or registration, all points in one request.
- The forecast starts from the current hour. Restart the script before the demo, otherwise the night of the plan may go beyond its limits.

## How to check that everything is working

Go through the list after launch.

1. **Loading.** Visible map of Kazan with scenario «Night rebalancing · 180 scooters, 4 vans», panel on the left, log on the right, player on top (the scenario starts on pause, clock 23:00).
2. **Browser Console** (F12 → Console): no red errors.
3. **Vans.** Four vans V1–V4 different colors, each with an icon on the map. Loading and distance increase in the left panel, “picked up” and “unloaded” appear in the log».
4. **Tiles.** «distance increases to 173,3 km, "Transported" to 103, «The deficit drops to 0 towards the end.
5. **Closures by click.** Point at the street in the van's path - hint «click to close this block from now». Click: toast «… closed · V1 detours …» s Undo, red area with an icon on the map, the plan goes around it, distance tiles and makespan updated, log entry and “Incidents”». Undo returns the plan. Illustrative demo (500 scooters) - on the list «City scenario»: there the Kremlin dam closures about 23:13 herself.
6. **Player.** Pause and play, rewind slider, speed ×20 / ×45 / ×90, "first" button».
7. **Map switches:** 2D / 3D, Scheme / Satellite, Light / Dark, “Street Graph” (nodes and edges along which the path is searched).
8. **traffic.** Switch Morning / Afternoon / Evening / Night: the streets are colored from green to red, and in our solver's scenario the plan is solved again - toast «Plan for morning traffic: 173.3 → 185.1 km, makespan 163 → 138 min», hours from the beginning of the period. Pointing outside shows multipliers by time of day.
9. **Weather by zone.**
   - «Forecast" draws precipitation zones from `weather.json`: rain - blue areas with drops, snow and sleet - falling rotating snowflakes on top of a light blue base. Particles exist only inside zones.
   - In the card: forecast time, temperature, share of the city under precipitation, source and update time.
   - «By plan clock" is turned on: the forecast goes along with the player's clock. If you move the weather slider, synchronization will turn off and you can scroll through 48 clock manually.
   - «Rain" and "Snow" - a demo front that passes through the city from the southwest. “Clear” removes precipitation.
   - A van that is currently in a rain zone will have “rain” appear in the status bar −15%» or "snow −30%».
10. **Groups of zones and the right panel.**
   - In the general plan, neighboring zones of the same district, whose signatures overlap each other, are glued together into one location pin with the number of zones and the signature “Vakhitovsky · 9 zones 65/65». When approaching, they break up into separate zones.
   - Clicking on a pile brings the map closer to the area and reveals it on the right. Clicking on a zone or van on the map highlights it in the list.
   - On the right are collapsible sections: “Districts and zones” (each district has how much it has, how much it needs and how much is missing), “Vans”, “Incidents”, “log”. Clicking on a line flies to the object, expanding the area shows it on the map.
11. **Scooters on the list.** Expand the area, then the street (each zone is collapsed separately and when expanded is shown on the map), or van: inside is a list of scooters. All lines of the panel are aligned to the same columns: name, status or charge, signal, quantity. The number, status (in service / discharged / broken / no connection), charge and age of the last signal are immediately visible. Clicking on a line reveals the model, power reserve, idle time, trips per day, distance, service and coordinates; “Show on map” circles the scooter. Clicking on a scooter on the map opens its card. When the van picks up the scooters, they move from the zone's list to the van's list.
12. **Scooters.** When approaching (zoom from 14.5) the dots turn into scooter icons. Scooter color - charge: green from 40%, orange 20–39%, red less 20% (the state of the zone is visible by the color of its circle and pin; there is a parking sign at the pin zone «P», the scooter has the silhouette of a scooter). When you select a street, the map zooms in 17, to the scooter - up to 18, so that places are visible.
13. **Vans.** Van on the map - one compact icon: number on top (V1), in the middle there is a car, at the bottom there is a pictogram of a scooter and how many there are in the back (the empty body is faded); click on the icon - tracking. The scooters themselves are in the van list on the right. Clicking on a van (on the map or on the right) turns on tracking: the camera keeps the van in the center, on top there is a sign “Follow the van” V1 ✕». Tracking can be removed by using a cross, dragging the map or selecting a zone.
14. **Reboot.** Time, speed, pause, map type (theme, 2D/3D, layers, weather), camera, expanded sections on the right, selected zone and scooter, van tracking are saved in `localStorage` once per second and when leaving the page. Reset: open page from `?reset` in the address (for example `http://localhost:8765/?reset`).

## What are assumptions here, not data?

- **traffic** — model: travel time OSM × multiplier by time of day and type of road. No real data on traffic.
- **weather**: zones are real (grid forecast), but slowdown −15% / −30% — assessment. Weather routes have not yet been recalculated. Between grid points values are interpolated, small showers are smaller ~6 km grid may not see.
- **Districts** zones are assigned manually by name in `index.html` (`DISTRICTS`), district boundaries are not used.
- **Scooter parameters** (number, charge, signal, breakdowns, model, distance, etc.) are generated randomly, but the same way every time you start. No real telemetry.
- **Zones and number of scooters** set manually in `build_data.py` (approximate coordinates).
- **Plan** illustrative demo - greedy mock; editor presets and scenario are solved by our solver.

## Productivity

When paused, the page hardly loads the processor: the map is redrawn only when changes occur. During playback, the animation runs at a frequency 30 frames per second, and the blur of glass panels is smooth (~0,4 c) is replaced by a dense background of the same tone - the appearance of the glass remains almost unchanged. If the laptop still gets warm, pause it or turn off the plug layer.
