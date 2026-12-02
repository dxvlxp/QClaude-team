# Setup and running the project

Step-by-step instructions for a new participant: what to install, what comes from where, how to run each part and what to do if something doesn’t work.
Project overview — [PROJECT.md](PROJECT.md). Next task — [SCENARIO_GENERATOR.md](SCENARIO_GENERATOR.md).

## 1. Repository and branch

```bash
git clone https://github.com/dxvlxp/QClaude-team.git
```

```bash
cd QClaude-team
```

The default branch is `main`. The hackathon submission requirements also call for a GitLab mirror.

## 2. What do you need on your computer?

| What | Version | Why | Required? |
|---|---|---|---|
| Python | 3.10+ (tested for 3.13; `.venv` — 3.12) | solver, server, tests, data collection | yes |
| Browser | Chrome, Safari or Firefox | website | yes |
| Internet | — | map tiles and JS-libraries with CDN, collecting data from OSM and Open-Meteo | yes, for the map |
| Node.js | any | only `node --check` to check the syntax of page scripts | no |
| git | any | — | yes |

Solver, server, tests and `weather.py` use **only standard library Python**: you don't need to install anything for them.

## 3. Launching the site and solver (without installing packages)

```bash
python3 server.py
```

- http://localhost:8765 — map (select city in the header, `?city=<slug>`);
- http://localhost:8765/bench.html — benchmark (`?case=<id>` or upload your Case JSON).

Other port: `python3 server.py --port 9000`. The server only listens `127.0.0.1`.

Solve one scenario and have it reviewed by an official evaluator:

```bash
python3 -m planner.bench solve benchmarks_v2/cases/hard_daytime_s100.json -o sol.json
```

```bash
python3 benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/hard_daytime_s100.json sol.json
```

The whole set (1000 scenarios, 8 processes, ~15 minutes) and summary:

```bash
python3 -m planner.bench run --out results/ours.csv --solutions results/solutions_ours
```

```bash
python3 -m planner.bench summary results/ours.csv
```

Run flags: `--cases <folder>` (your set), `--workers N`, `--limit N` (first N scenarios).

## 4. Collection of map data (needed `.venv` s OSMnx)

Only necessary if you change cities, zones or plan. The finished data is already in the repo (`mockup/data.json`, `mockup/cities/`).

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install osmnx==2.2.0
```

OSMnx will pull up NetworkX, GeoPandas, Shapely, pyproj, pandas, NumPy and requests (verified versions - in [PROJECT.md §8](PROJECT.md#8-libraries-services-and-data)).

Collect the city (slug: `kazan`, `yoshkar-ola`, `nizhnekamsk`, `almetyevsk`, `elabuga`, `baltasi`) or all at once:

```bash
.venv/bin/python mockup/build_city.py kazan
```

```bash
.venv/bin/python mockup/build_city.py all
```

Add district boundaries to already assembled cities (without reassembly, ~2 min for everything from cache OSM):

```bash
.venv/bin/python mockup/build_city.py shapes all
```

Weather for the city (or `all`):

```bash
.venv/bin/python mockup/weather.py kazan
```

Old map of Kazan on requirements scale (`mockup/data.json`, uses it `planner/demo.py`):

```bash
.venv/bin/python mockup/build_data.py
```

What happens:

| File | What's inside |
|---|---|
| `mockup/cities/<slug>.json` | street graph, traffic by road class, parking (zones), scooters, vans with routes, accidents, metrics |
| `mockup/cities/<slug>.weather.json` | forecast for 48 h on a grid of points above the city |
| `mockup/cities/index.json` | list of collected cities for select |

New city: add a line to `CITIES` in `mockup/build_city.py` (name, request OSM, population, scooters, zones, vans, minimum distance between zones), collect city and weather. No more scooters 500, otherwise the page is slow.

## 5. External services

Keys API and no registration required.

| Service | Where is it used? | When |
|---|---|---|
| OpenStreetMap through Overpass API (OSMnx) | graph of roads, parking zones, areas | during assembly; cache in `mockup/.cache/` |
| Nominatim | city boundary by name | during assembly |
| Open-Meteo | weather forecast | during assembly `weather.py` |
| unpkg (CDN) | deck.gl 9.1.4, MapLibre GL 4.7.1 | when opening `index.html` |
| CARTO, OpenFreeMap, Esri | backgrounds, fonts, 3D-buildings, satellite | when opening `index.html` |

`bench.html` works without external libraries.

## 6. Tests

```bash
python3 -m unittest planner.test_bench planner.test_planner
```

```bash
cd benchmarks_v2 && python3 -m unittest test_benchmark
```

Checking the syntax of page scripts (if installed Node.js):

```bash
python3 -c "import re;s=open('mockup/index.html',encoding='utf-8').read();open('/tmp/page.js','w').write('\n'.join(re.findall(r'<script>(.*?)</script>',s,re.S)))" && node --check /tmp/page.js
```

## 7. Claude Code

`.claude/launch.json` starts the server for the built-in browser (`python3 server.py --port 8765`).

Work plans - in `.claude/tasks/`:
- `scooter-rebalancing.md` — main task;
- `cities.md` — cities;
- `scenario-generator.md` — scenario generator.

They are updated after every important decision.

## 8. Common problems

| What is visible | Why | What to do |
|---|---|---|
| Page shows old version | the browser took the file from the cache | the server is already sending `Cache-Control: no-cache`; restart the server and update with Shift |
| `Address already in use` | port 8765 busy with previous server | stop it or start it from `--port 9000` |
| City assembly drops from `413` from Overpass | too detailed city boundary in the request | already manages through a simplified border (`area()` in `build_city.py`); if it pops up in a new city - zoom in `simplify` |
| The city is being assembled 5–6 minutes | queue Overpass | wait; reassembly is taken from the cache `mockup/.cache/` |
| «not collected: ..." at the end `build_city.py all` | network or Overpass dropped one city | run it again, the rest are already collected |
| Forecast “ended” on the map | the forecast is taken from the hour of assembly to 48 h forward | restart before demo `weather.py` |
| The map is in strange condition after edits | the page stores the view in `localStorage` | open from `?reset` |
| Blank map, errors CDN in the console | no internet or CDN unavailable | the map needs internet; `bench.html` works without it |

## 9. Team Rules

- Commit and push - when agreed; branch `claude-plan`.
- `benchmarks_v2/` and `visualizer/` — general course code, do not edit.
- Large generated solution files (`results/solutions_ours/`, `results/run.log`) and `.venv/`, `mockup/.cache/` — in `.gitignore`.
- Third-party functionality is listed in [PROJECT.md §9](PROJECT.md#9-third-party-functionality-for-the-presentation) - for slide.
