# QClaude Liquid Glass — design system for presentation and new pages

A document for AI and humans who make app-style slides, pages and pictures QClaude (scooter rebalancing map, `mockup/index.html`).
Live examples: `mockup/design/index.html` → http://localhost:8765/design/ (after `python3 server.py`).

## Files

| File | What's inside | To whom |
|---|---|---|
| `tokens.json` | all tokens: light and dark theme colors, glass, fonts, sizes, radii, motion, map markers, slide rules | AI, generators, code |
| `tokens.css` | the same tokens as CSS-variables + ready-made classes `qc-*` (glass, cards, tiles, lines, buttons, slides 16:9) | any HTML-page or slide |
| `icons.js` | 31 interface icon, `QCIcons.ic(name)` and `QCIcons.hydrate()` | icon pages |
| `index.html` | showcase: palette, typography, components, map markers, 6 slide layouts with code | people |

Source of truth — `mockup/index.html`. If the colors or glass change there, update `tokens.css` and `tokens.json`. Icons: copy block `const ICONS = {…};` from `index.html` in `icons.js` (between `(function () {` and `const ic`).

## Character

- **iOS «Liquid Glass» on top of the map.** The content lies on translucent glass panels; below them is a map of the city (or its soft imitation `qc-mapbg`).
- **System fonts Apple** (SF Pro, on other OS — Segoe UI / Roboto). Numbers — SF Pro Rounded with tabular figures.
- **Color is meaning, not decoration.** Blue = shortage (not enough scooters), orange = excess, green = norm/success, red = road closure/error. 8 van colors for vans only.
- **Two theme**, both are full. Dark - for satellite substrate and projector.
- Calm and tight: one large number per screen, the rest are signatures 12–15 px, separators 0,5 px.

## Connection

```html
<link rel="stylesheet" href="tokens.css">
<script src="icons.js"></script>
<body class="qc" style="background: var(--bg)">
  …
  <script>QCIcons.hydrate()</script>
</body>
```

Dark theme: `<html data-theme="dark">` or class `.dark` on the container (`.light` — forced light). Without an attribute, the theme follows the system.

## Tokens (in short)

| Token | Light | Dark | Meaning |
|---|---|---|---|
| `--blue` / `--deficit` | #007AFF | #0A84FF | scarcity, links, focus |
| `--orange` / `--surplus` | #FF9500 | #FF9F0A | excess, warning |
| `--green` / `--ok` | #34C759 | #30D158 | norm, “ours is better» |
| `--red` / `--danger` | #FF3B30 | #FF453A | Accident, closures, error |
| `--yellow` | #FFCC00 | #FFD60A | light traffic |
| `--v0…--v7` | #5856D6 #30B0C7 #FF2D55 #AF52DE #A2845E #008080 #C75A96 #646E82 | lighter | van i → `--v{i % 8}` |
| `--label` | #0B0B0F | #FFF | main text |
| `--label2` | rgba(40,40,48,.62) | rgba(235,235,245,.62) | signatures |
| `--sep` | rgba(60,60,67,.16) | rgba(255,255,255,.12) | separators 0,5 px |
| `--fill` / `--fill2` | gray 14% / 22% | white 8% / 16% | control background / selected |
| `--bg` | #F2F2F7 | #000 | canvas |
| `--rain` / `--snow` | #0A84FF / #5AC8FA | — | precipitation zones |

traffic: green → yellow → orange → red (free, ×1.1, ×1.35, ×1.7+).

App Typography: Time 46/700, tile meaning 22/700, panel title 20/700, section 17/700, text 15/400, string 14/600, signature 13/500, tile key 12/600, badge 11/600. Interletter −0.01em (text), −0.02em (headers).

Radii: panel 30, card 20, application icon 14, square icon 10, everything is round — 99 px. Panel offset from screen edge 14 px, tile gap 8 px, list string from 50 px height.

## Components (HTML-recipes)

Glass panel - for everything that lies on top of a map or photo:

```html
<div class="qc-glass" style="padding:18px 14px">…</div>
```

Inside the panel there are cards `qc-card` (not glass in glass).

Metric Tiles:

```html
<div class="qc-tiles">
  <div class="qc-card qc-tile">
    <div class="k"><i data-i="route"></i>Distance</div>
    <div class="v">22,3 <small>km</small></div>
  </div>
</div>
```

List lines (vans, zones):

```html
<div class="qc-card">
  <div class="qc-row">
    <div class="qc-sq"><i data-i="van"></i></div>
    <div class="grow"><div class="t1"><span class="qc-dot" style="--c:var(--v0)"></span>Van V1</div><div class="t2">travels → School №39</div></div>
    <div class="qc-num">7/10</div>
  </div>
</div>
```

Status badges: `<span class="qc-pill is-ok">balanced</span>`, `is-deficit`, `is-surplus`, `is-danger`.
Segments: `<div class="qc-seg"><button class="on">Night</button><button>Morning</button></div>`.
Switch: `<label class="qc-switch"><input type="checkbox" checked><span></span></label>`.
Round buttons and panel: `<div class="qc-glass qc-bar-pill"><button class="qc-round is-on"><i data-i="cube"></i></button>…</div>`.
Toast accident: `<div class="qc-glass qc-toast"><div class="qc-sq" style="color:var(--red)"><i data-i="alert"></i></div>…</div>`.
Legend: `<div class="qc-legend"><span style="--c:var(--surplus)">surplus</span>…</div>`, lines — `qc-legend is-lines`.

Map markers (drawn with pictures, described in `tokens.json → map_marker`): round pin zone with white «P» status colors; drop-heap with the number of zones; van icon (number / car / scooters in the back, leg with a dot on the road); square red pin road accident with «!».

## Slides

Canvas 16:9, layout on 1280×720, all dimensions inside are in `cqw` (1cqw = 1% slide width), so the slide looks the same in preview and full screen.

```html
<section class="qc-slide">
  <div class="qc-mapbg"></div>            <!-- or <img> with a map image -->
  <div class="qc-slide-in">
    <div class="qc-kicker">benchmark · 1000 scenarios</div>
    <h2 class="qc-title">distance in 2–4 times shorter greedy</h2>
    <p class="qc-subtitle">Annealing on top greedy, inspection by an official evaluator</p>
    …
    <div class="qc-foot"><span>QClaude · Intro to AI</span><span>3 / 12</span></div>
  </div>
</section>
```

Text classes: `qc-kicker` (1.25cqw, caps), `qc-title` (4.4cqw/700), `qc-subtitle` (1.9cqw), `qc-hero` (9cqw — one main number), `qc-body` (1.7cqw), `qc-caption` (1.15cqw). Columns: `<div class="qc-cols" style="--n:3">`.

Six layouts (all are on the showcase with the code):

1. **Title** — title, subtitle, command; on the right is a glass panel preview of the application (clock, tiles).
2. **One digit** — `qc-hero` with the main result + 2–3 explanation lines + source badge.
3. **Comparison** — table «greedy / ours / winnings” by levels + columns `qc-bar`.
4. **How it works** — 3–4 steps from left to right (Case JSON → solver → evaluator → site), each - a card with an icon.
5. **Map** — full screen snapshot of the map, on top 1–2 glass panels with signature.
6. **Results / further** — pros and cons in two columns, plan, contribution of participants.

Slide Rules:

- One slide - one thought; the title is the conclusion, not the topic (“distance in 2–4 times shorter" and not "Results»).
- One large number per slide. Numbers — `qc-num`, with smaller units (`<small>`).
- There is only glass on top of the map image. On a flat background you can `qc-card`.
- Fields 5cqw from all sides, bottom — `qc-foot` (slide title and number).
- No more 2 accent colors on the slide, and only in meaning (green = better, red = problem).
- For the projector - dark theme (`.dark` on `qc-slide`).

## Facts for slides (verified)

Sources: `docs/PROJECT.md`, `docs/benchmark_results.md`, `results/ours.csv`.

| Level | greedy, km | ours, km |
|---|---|---|
| easy | 18,39 | 8,27 |
| medium | 71,80 | 22,26 |
| hard | 216,46 | 52,64 |

- 1000 / 1000 scenarios solved completely (complete), all stops have obvious `edge_ids`; every solution is tested `benchmark.py evaluate`.
- Shorter than greedy in 992 scenarios, equally in 8, longer - in 0.
- Solver: Annealing (4 restart) on top greedy benchmark, paths taking into account the time of closures, the best option is chosen by the official evaluator.
- Website: section “benchmark”» (`bench.html`) and map 6 cities (Kazan 500 scooters / 59 zones / 8 vans, Yoshkar-Ola, Nizhnekamsk, Almetyevsk, Elabuga, Baltasi) on data OpenStreetMap and Open-Meteo.
- Third-party functionality: `benchmarks_v2` (general course benchmark), `visualizer/` (general visualizer), library `planner/` (participant LLIuLLIyJIuku).

## Don't do

- Do not introduce new colors and fonts; don't use gradient titles, emojis as icons, heavier shadows `--g-shadow`.
- Do not place glass on glass; do not make cards for the entire slide.
- Don't paint the van with a semantic color and don't use blue/orange outside of the "scarcity/surplus" meaning».
- Do not specify colors using literals in components - only `var(--…)`, otherwise the dark theme will break.
- Do not write “Results” or “Architecture” in the headings - only the conclusion.
