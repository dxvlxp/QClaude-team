# Cities: real-life scale of scooters, vans and parking

## Goal
Map (section “Map of Kazan”», `mockup/index.html`) shows rebalancing on a scale close to reality, and for several cities separately, with a city selection on the page:
Kazan, Yoshkar-Ola, Baltasi, Elabuga, Nizhnekamsk, Almetyevsk.
benchmark (`bench.html`, `planner/bench.py`) don’t touch it - the scale is set there in the technical specifications (150–200 scooters, 2–5 vans).

## Phases
| # | Phase | Done when | Status |
|---|---|---|---|
| 1 | Universal city assembly + Kazan in real scale + city selection on the page | `mockup/build_city.py kazan` builds `cities/kazan.json`; page with `?city=kazan` shows 500 scooters, 60 zones, 8 vans; city select; no errors in the console | ✅ |
| 2 | The rest 5 cities | everyone has their own `cities/<city>.json` (graph OSM, parking, scooters, vans, accidents), weather by city frame; each one is verified in the browser | ✅ |
| 3 | Documentation | `docs/PROJECT.md`, `mockup/README.md` — cities, numbers, assumptions, how to collect | ⏳ |

## Solutions
- 02.12 — real landmarks in Kazan: Whoosh delivered ~4,9 thousand scooters; parking ~1,4 thousand (it was proposed to reduce to 772), capacity 8–13 thousand places (business-gazeta.ru, kommersant.ru/doc/7674908). For other cities - in proportion to the population (assumption, in defense we speak directly).
- 02.12 — new script `mockup/build_city.py`, not an edit `build_data.py`: `planner/demo.py` uses his partner `build_data.load_graph/nearest/ZONES/VANS`. Old `data.json` remains as Kazan · scale of technical specifications».
- 02.12 — we take parking from points OSM (stops and stations, universities, shopping centers and offices, parks and recreational areas, schools and residential areas), we thin out according to the minimum distance; district - from administrative boundaries OSM, if there is, otherwise on the cardinal points from the center.
- 02.12 — **at the user's request: no more 500 scooters and fewer stops**, so that the page does not slow down. Kazan 500 / 60 zones / 8 vans; Yoshkar-Ola 170/22/4; Nizhnekamsk 150/20/3; Almetyevsk 110/15/3; Yelabuga 70/10/2; Baltasi 30/5/2. The remaining cities are from Kazan by population (assumption).
- 02.12 — `build_data.py` generalize (zones, vans, place - parameters, old constants by default), the router stores predecessors instead of all paths (less memory). API for `planner/demo.py` (`load_graph`, `nearest`, `ZONES`, `VANS`) save.

## Current Status (02.12, ~03:50)
- Phase 2 ready, not committed. All collected 6 cities (`mockup/cities/*.json` + `*.weather.json`, list `index.json`):

  | City | Females. | Zone | Furg. | Transport | Districts | Road accident |
  |---|---|---|---|---|---|---|
  | Kazan | 500 | 59 | 8 | 168 | 7 districts OSM | Fermskoye Highway |
  | Yoshkar-Ola | 170 | 22 | 4 | 63 | cardinal directions | st. Builders |
  | Nizhnekamsk | 150 | 20 | 3 | 48 | cardinal directions | Sobolekovsky tract |
  | Almetyevsk | 110 | 15 | 3 | 34 | cardinal directions | Zarechnaya st.. |
  | Yelabuga | 70 | 10 | 2 | 21 | Center/West | st. Builders |
  | Baltasi | 30 | 5 | 2 | 7 | Center/West | st. G. Baroudi |
- «Kazan · scale of technical specifications» (`data.json`) removed from the list of cities at the request of the user; the file remains (the server takes plugs from it, a backup option). Individual scenarios - then with your select.
- Assembly rake: at detailed boundaries Overpass answers 413 → simplified border requests (`area()`: simplify → rude buffer → simplify), points are filtered out according to the present; the border of the city itself (“urban settlement”) is not considered districts (need ≥2 different); The mistake of one city does not stop the rest; a van without tasks receives a route from one point (start). City Assembly ~5–6 min due to queue Overpass, repeated - from cache.
- Page: van icon - one label (number / car / scooters in the back) with a leg and a dot on the ground; `posAt` only gives away [lon, lat] (Previously, time went up in height - vans “floated” in 3D). The record player is at the top; traffic accident toast and “Follow” under it, hidden ones are transparent. Bottom panel: 2D/3D, scheme/satellite, theme, street graph | − / + / compass (north, again - without tilt) / scale in text; The “Map” block on the left has been removed. Weather by city frame from the forecast file; precipitation zones - stroke + transparent fill (rain blue, snow blue), particles ~130 instead of 500. Server: `Cache-Control: no-cache` for statics, 404 no longer disconnects.
- Improvements UI: scale - a separate glass plate to the right of the lower tablet (same style `.lg`, buttons do not move); precipitation contour - thin line 1,5 px (marching squares on the grid 240×140, `LineLayer wx-edge`), fill - raster without edging; select in the header - only city names (scenarios - separately), its own indented arrow; when playing, the blur of glass is smoothly replaced by a dense tint (`@property --g-tint`, transition 0,4 c) - the view does not jump.
- District boundaries: `district_shapes` in `cities/<slug>.json` (Kazan — 7 polygons OSM admin_level 9, the rest are cardinal sectors ∩ city border), `build_city.py shapes <slug|all>` adds without reassembly. Only the selected area is circled on the map (click on the area or zone), the van removes the selection.
- Tested in browser: all 6 cities, light and dark theme, all panel buttons; no errors.

## Next step
Phase 3: documentation (`docs/PROJECT.md`, `mockup/README.md` — cities, panels, assumptions). Then - select individual scenarios (according to the user). Commit - when the user says.
