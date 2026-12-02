# Translation of the project into English

## Goal
The entire repository is in English: interface, data, documentation, comments in the code (user: “all data is needed in English, all repo”). Plus changing the city without reloading the page.

## Volume (measured 2026-12-02, lines with Cyrillic alphabet)
- Pages: `mockup/index.html` 207, `mockup/design/index.html` 140, `mockup/bench.html` 65, `mockup/design/tokens.css` 22 (comments).
- Data collectors: `build_data.py` 58, `build_city.py` 52, `weather.py` 16, `server.py` 9, `planner/bench.py` 5.
- Data: `mockup/cities/*.json` — names of cities, districts, streets, zones from OSM (Kazan ~24 thousand words), `mockup/data.json`, `cities/scenarios/*.json`.
- Documents: `docs/PROJECT.md` 192, `SCENARIO_GENERATOR.md` 113, `mockup/README.md` 88, `DESIGN.md` 85, `SETUP.md` 65, `README.md`, `benchmark_results.md`.

## Phases
1. ✅ **Map interface** (`mockup/index.html`): all lines UI, aria-label, toasts, log, tips, formats (km → km, «h min» → h min, decimal point), days/slots, weather. Done: there is no Cyrillic alphabet on the page, except for the names from the data; no errors in the console.
2. ✅ **benchmark, editor, server, Python**: `bench.html` (scenario.html was already English.), `server.py` (`KIND_RU` → `KIND_NAME`: Residential/Business/Transit/Leisure/Stations), `planner/bench.py` (summary), `mockup/weather.py`. Data collectors (`build_city.py`, `build_data.py`, `build_scenarios.py`, `planner/demo.py`) moved into phase 3 — their strings are the data. Done: three pages without Cyrillic, tests pass.
3. ✅ **City data + collectors**: `mockup/translit.py` — `en()`: EXACT (cities, districts of Kazan, cardinal directions, types of zones, famous places) → type of street to the end (“Kirova Street» → «Kirova Street», «m. X» → «X Metro») → dictionary of words → transliteration (BGN-similar + Tatar letters, «2-th» → «2nd»). Idempotent in Latin. `python3 mockup/translit.py apply` rewrote data.json, weather.json, cities/*.json, cities/scenarios/*.json — There is no Cyrillic alphabet. Collectors: English constants (SECTORS, TYPE_NAME, Center/Other/Unnamed Street, demo-ZONES, names of cities), names from OSM translated upon recording (`en_tree` in `build_data.build`, `add_shapes`), districts — `en()` immediately, comparison of boundaries OSM by `en(name)`. Queries to the geocoder OSM left in Russian (cache keys). `planner/demo.py`, `build_scenarios.py`, table `DISTRICTS` in index.html — in English names.
4. ⏳ **Design system and documentation**: `mockup/design/*`, `docs/*.md`, README. Done: documents in English, links intact.

## Solutions
- Translation - replacing lines in code, without i18n-mechanism and language switch (not asked for; simpler and faster).
- User (2026-12-02): we translate everything - website, data, documentation, comments in the code; names of streets/districts — OSM `name:en`, otherwise transliteration.

## State (after phase 1)
- `mockup/index.html`: all UI, aria-label, tips, log, formats (dot, km/min/h, days Sun…, months) and comments - in English, `lang="en"`. The Cyrillic alphabet remains only in `DISTRICTS` (phase 3).
- Change city **without reboot** (`switchCity`): layers deck.gl and the lists go dark (`body.switching`), data is replaced (`prepData`), camera flies `flyToData` (zoom out → move → zoom in, 1.7 s, tilt/rotation is preserved), layers appear on 60% flight. All `view` (2D/3D, theme, background, traffic, weather) is saved. URL through `history.pushState`, «back" works (`popstate`). State of the city (time, opened lists) - from its `localStorage`.
- `init` divided: `prepData()` (data) + `makeMap()` (map). weather — `loadWeather()` (restarts when changing city, ignores outdated answer).
- From the benchmark page (`?case=`) selecting a city still reloads the page, but brings the view and camera through `sessionStorage` (`HOP`/`takeHop`) and flies over.
- Tested in browser: Kazan → Almetyevsk (3D, dark, satellite) without reboot, “back”, quick double change, no errors in the console.
- Phase 1 + change of city + merger - launched (e331d5f).

## State (after phase 2)
- Translated `bench.html`, `server.py`, `planner/bench.py`, `mockup/weather.py`; tests pass, bench.html without Cyrillic (hard_daytime_s100: 50.54 km, −73% vs greedy).
- Mobile layout (at the user's request): in compact mode (≤1180 px) time strip (`#scrub`) hidden, player (pause, ×20/×45/×90, reset) - in the upper right corner; ≤600 px — vertical column, panels (`#side/#right`) on top of it (z 8). `PAD()` takes into account the column. Verified 375×812 and 768×1024.
- Launched (6bcd042).

## State (after phase 3)
- Data and collectors - English. (see phase 3). Tests pass, `planner.demo` works.
- At the user's request: when changing the scenario (city scenario and «Custom scenarios») are saved 2D/3D, theme, background (`carryView()` → sessionStorage `HOP` → `takeHop`, now for `?case=`), the camera flies over and shows the whole scenario (`flyToData`).
- Phone (≤600 px): player - one line at the top right: pause, speed button `#spdBtn` (shows ×N, opens menu ×20/×45/×90), reset; «Scenario & metrics» → «Scenario». Numbers in the speed buttons in the center (tabular-nums). Verified 375×812.
- City scenarios are changing **without reboot**: `switchCity` summarized in `switchData(city, scenario)`. Transferred `KEEP` = 2D/3D, theme, background, plugs, graph; the rest `view` — from the scenario (`prepData`), saved state of the city or `VIEW0`; slot/plug signatures revert to `LABEL0`. The scenario always starts from the beginning. URL and “back” - through history. Verified: Kazan → Munir Concert → demo → back.
- Block «Custom scenarios» removed from the map (user): one select «City scenario» + glass button «Editor» (`.lg.edbtn`). Synthetic cases remained in bench.html. Next is the scenario editor: `.claude/tasks/scenario-editor.md`.
- Signatures on the backing CARTO partially in the local language (other people's tiles) - you can change the style of the signature `name:en`, wasn't done.
- `results/summary.md` — old Russian conclusion `bench summary`: regenerate in phase 4.
- Not committed.

## Next step
Phase 4.
