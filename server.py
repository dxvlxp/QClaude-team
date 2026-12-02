"""Local server: serves mockup/ and solves benchmarks_v2 cases for the page.

    python3 server.py            # http://localhost:8765
    python3 server.py --port 9000

API
  GET  /api/cases               list of cases in benchmarks_v2/cases
  GET  /api/solve?case=<id>     solve a case from the set
  POST /api/solve               body = Case JSON (benchmarks_v2 format)
Both solve calls return a data.json-like view for mockup/index.html with an
extra "bench" block: our metrics, greedy metrics and the Solution JSON.
  GET  /api/bench?case=<id>     raw result for bench.html: case, node x/y,
  POST /api/bench               evaluator replay of ours, greedy metrics, Solution JSON
  GET  /api/summary             set-wide tables from results/ours.csv
  POST /api/replan              a road closes while the vans drive: body =
                                {case_id | case, solution?, minute, edge_ids};
                                answer = new plan from that minute, metrics
                                before/after, reroute log (planner/live.py)
  POST /api/replan-map          the same on the city map: body = {source: {kind:
                                preset|scenario|case, id}, closures: [{minute,
                                street}], period?} (street = index in the map's
                                streets; period = traffic of another time of day:
                                the plan is solved again for it);
                                answer = map data of the re-planned scenario + "live" log
"""

import argparse
from functools import lru_cache
from html import escape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import math
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from planner import bench, live
from scenarios import generate as scenarios

CUSTOM = scenarios.ROOT / 'scenarios' / 'benchmarks'
SAVED = scenarios.ROOT / 'scenarios' / 'saved'          # made in the editor, local only (gitignored)
LIBRARY = scenarios.ROOT / 'scenarios' / 'library'      # editor scenarios kept in the repo


def scenario_files(folder):
    """Case files only: next to each case lie <id>.spec.json (editor settings) and <id>.map.json (map data)."""
    return sorted(p for p in folder.glob('*.json') if not p.name.endswith(('.spec.json', '.map.json')))


def case_path(case_id):
    scenarios.slug(case_id)
    for folder in (CUSTOM, SAVED, LIBRARY, CASES):
        path = folder / f'{case_id}.json'
        if path.is_file():
            return path
    raise FileNotFoundError(case_id)


ROOT = Path(__file__).resolve().parent
WEB = ROOT / "mockup"
CASES = ROOT / "benchmarks_v2" / "cases"
MAX_BODY = 8 * 1024 * 1024
KAZAN = (49.1221, 55.7887)               # lon, lat of the projection origin
PERIODS = ("morning", "daytime", "evening", "night")
START_CLOCK = {"morning": 7, "daytime": 11, "evening": 17, "night": 23}
KIND_NAME = {"residential": "Residential", "business": "Business", "transit": "Transit",
             "leisure": "Leisure", None: "Stations"}
SLOTS = ["morning", "day", "evening", "night"]


def _base():
    try:
        return json.loads((WEB / "data.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


BASE = _base()


def metrics(res):
    return {k: res[k] for k in ("complete", "unmet_target", "distance_km", "makespan_minutes",
                                "reroute_count")}


def sunflower(pos, n, step=7.0):
    """n scooter spots around pos, about `step` metres apart."""
    lon, lat = pos
    k_lon = 111_320.0 * math.cos(math.radians(lat))
    out = []
    for k in range(n):
        r = step * math.sqrt(k + 1.5)
        a = k * 2.399963
        out.append([round(lon + r * math.cos(a) / k_lon, 7), round(lat + r * math.sin(a) / 110_540.0, 7)])
    return out


def coords(case):
    """Node x/y in km; control cases have none, so lay them out by road length (stress layout)."""
    if all("x_km" in n and "y_km" in n for n in case["nodes"]):
        return {n["id"]: (n["x_km"], n["y_km"]) for n in case["nodes"]}
    ids = [n["id"] for n in case["nodes"]]
    ix = {k: i for i, k in enumerate(ids)}
    n = len(ids)
    d = [[math.inf] * n for _ in range(n)]
    for i in range(n):
        d[i][i] = 0.0
    for e in case["edges"]:
        a, b = ix[e["from"]], ix[e["to"]]
        d[a][b] = d[b][a] = min(d[a][b], e["distance_km"])
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    far = max((x for row in d for x in row if x < math.inf), default=1.0) or 1.0
    p = [[math.cos(2 * math.pi * i / n) * far / 2, math.sin(2 * math.pi * i / n) * far / 2] for i in range(n)]
    for _ in range(400):
        for i in range(n):
            nx = ny = w = 0.0
            for j in range(n):
                if i == j:
                    continue
                dij = d[i][j] if d[i][j] < math.inf else far * 1.5
                dx, dy = p[i][0] - p[j][0], p[i][1] - p[j][1]
                cur = math.hypot(dx, dy) or 1e-6
                wij = 1.0 / (dij * dij)
                nx += wij * (p[j][0] + dij * dx / cur)
                ny += wij * (p[j][1] + dij * dy / cur)
                w += wij
            if w:
                p[i] = [nx / w, ny / w]
    return {k: tuple(p[ix[k]]) for k in ids}


def along(line, t0, t1, m0, km):
    """Points of a road shape with the time and distance at each point, spread by length."""
    seg = [math.hypot((b[0]-a[0]) * math.cos(math.radians(a[1])), b[1]-a[1]) for a, b in zip(line, line[1:])]
    total, run, out = sum(seg) or 1, 0.0, []
    for p, d in zip(line[1:], seg):
        run += d
        f = run / total
        out.append([p[0], p[1], round(t0 + (t1 - t0) * f, 2), round(m0 + km * 1000 * f, 1)])
    return out


def view(case, out, *, geographic=False, shape=None):
    """Turn a case and its evaluated solution into the mockup data.json shape.

    shape: optional road shapes {edge id: [[lon, lat], …]} (editor scenarios), so routes follow the streets."""
    shape = shape or {}
    xy = coords(case)
    xs = [p[0] for p in xy.values()]
    ys = [p[1] for p in xy.values()]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    k_lon = 111.32 * math.cos(math.radians(KAZAN[1]))
    pos = {k: [round(KAZAN[0] + (x - cx) / k_lon, 7), round(KAZAN[1] + (y - cy) / 110.54, 7)]
           for k, (x, y) in xy.items()}
    center = list(KAZAN)
    if geographic:
        pos = {n["id"]: [n["lon"], n["lat"]] for n in case["nodes"]}
        center = [(min(p[i] for p in pos.values()) + max(p[i] for p in pos.values())) / 2 for i in range(2)]

    center = list(KAZAN)
    if all("lon" in n and "lat" in n for n in case["nodes"]):
        pos = {n["id"]: [n["lon"], n["lat"]] for n in case["nodes"]}
        center = [(min(p[i] for p in pos.values()) + max(p[i] for p in pos.values())) / 2 for i in range(2)]

    # streets: one line per road pair, jam = slowdown vs the fastest road minute/km in the case
    pace = min(e["travel_minutes"][p] / e["distance_km"] for e in case["edges"] for p in PERIODS)
    streets, seen = [], set()
    for e in case["edges"]:
        key = tuple(sorted((e["from"], e["to"])))
        if key in seen:
            continue
        seen.add(key)
        streets.append({"path": shape.get(e["id"]) or [pos[e["from"]], pos[e["to"]]],
                        "name": e.get("name") if geographic or shape else f"{key[0]}–{key[1]} · {e['distance_km']:.2f} km",
                        "cls": e.get("class", "medium") if geographic or shape else "medium",
                        "jam": [round(e["travel_minutes"][p] / e["distance_km"] / pace, 2) for p in PERIODS]})

    res = out["result"]
    sidx = {s["id"]: i for i, s in enumerate(case["stations"])}
    drops = {s["id"]: 0 for s in case["stations"]}
    for r in res["routes"]:
        for v in r["visits"]:
            drops[v["station_id"]] += v["drop"]
    zones = [{"name": escape(s["name"]) if s.get("name") else f"{s['id']} · {s['node_id']}", "type": s.get("kind") or "station",
              "district": escape(KIND_NAME.get(s.get("kind"), s.get("kind")) or ""),
              "pos": pos[s["node_id"]], "current": s["available"], "target": s["target"],
              "slots": sunflower(pos[s["node_id"]], s["available"] + drops[s["id"]] + 2)}
             for s in case["stations"]]

    edges = {e["id"]: e for e in case["edges"]}
    starts = {t["id"]: t["start_node_id"] for t in case["trucks"]}
    vans = []
    natural = lambda r: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", r["truck_id"])]   # v2 before v10
    for i, r in enumerate(sorted(res["routes"], key=natural)):
        tid = r["truck_id"]
        p0 = pos[starts[tid]]
        trip, m = [[p0[0], p0[1], 0.0, 0.0]], 0.0
        for tr in r["traversals"]:
            e = edges[tr["edge_id"]]
            a, b = pos[e["from"]], pos[e["to"]]
            t0, t1 = tr["depart_minute"] * 60, tr["arrive_minute"] * 60
            if trip[-1][2] < t0 - 1e-6:
                trip.append([a[0], a[1], round(t0, 2), round(m, 1)])
            if e["id"] in shape:
                trip.extend(along(shape[e["id"]], t0, t1, m, e["distance_km"]))
            else:
                trip.append([b[0], b[1], round(t1, 2), round(m + e["distance_km"] * 1000, 1)])
            m += e["distance_km"] * 1000
        legs, prev = [], 0.0
        for v in r["visits"]:
            ta = v["at_minute"] * 60
            for action, qty in (("drop", v["drop"]), ("pickup", v["pickup"])):
                if qty:
                    legs.append({"zone": sidx[v["station_id"]], "action": action, "qty": qty,
                                 "t0": round(prev, 2), "t_arr": round(ta, 2), "t_dep": round(ta, 2),
                                 "load_after": v["load_after"]})
            prev = ta
        vans.append({"id": tid, "color": [0, 0, 0], "cap": 10, "trip": trip, "legs": legs,
                     "end": round(r["minutes"] * 60, 2), "km": round(r["distance_km"], 2)})

    closures = []
    for ev in sorted(case["events"], key=lambda ev: ev["at_minute"]):
        done = set()
        for eid in ev["edge_ids"]:
            e = edges[eid]
            key = tuple(sorted((e["from"], e["to"])))
            if key in done:
                continue
            done.add(key)
            closures.append({"t": ev["at_minute"] * 60, "street": e.get("name") if geographic or shape else f"{key[0]}–{key[1]}",
                             "coords": shape.get(eid) or [pos[e["from"]], pos[e["to"]]]})

    period = case["period"]
    g = out["greedy_result"]
    return {
        "center": center,
        "start_clock": case.get("start_seconds", START_CLOCK.get(period, 23) * 3600),
        "slots": SLOTS, "plan_slot": SLOTS[PERIODS.index(period)],
        "traffic": BASE.get("traffic", {}),
        "streets": streets,
        "zones": zones,
        "nodes": [pos[n["id"]] for n in case["nodes"]],
        "vans": vans,
        "block": None,
        "closures": closures,
        "metrics": {
            "makespan": res["makespan_minutes"] * 60,
            "distance_km": round(res["distance_km"], 2),
            "scooters": sum(s["available"] for s in case["stations"]),
            "makespan_no_block": res["makespan_minutes"] * 60,
            "moved": sum(l["qty"] for v in vans for l in v["legs"] if l["action"] == "pickup"),
        },
        "bench": {
            "id": case.get("id", "upload"), "difficulty": case.get("difficulty", ""),
            "period": period, "deadline_minutes": case["deadline_minutes"],
            "method": out["method"], "runtime_ms": round(out["runtime_ms"]),
            "ours": metrics(res), "greedy": metrics(g),
            "nodes": len(case["nodes"]), "edges": len(case["edges"]),
            "stations": len(case["stations"]), "trucks": len(case["trucks"]),
            "events": len(case["events"]),
            "solution": out["solution"],
        },
    }


def solve_view(case):
    bench.B.validate_case(case)
    return view(case, bench.solve(case))


@lru_cache(maxsize=64)
def solved(case_id):
    """Solve a case from the set once; both pages reuse the result."""
    path = case_path(case_id)
    case = bench.B.read_json(path)
    return case, scenarios.solve(case)      # editor scenarios with their own limits, everything else by the course rules


def city_scenarios(city):
    """Saved editor scenarios of a city for the map's "City scenario" list: local ones first, then the repo library."""
    out, seen = [], set()
    for folder, source in ((SAVED, "saved"), (LIBRARY, "library")):
        for path in scenario_files(folder):
            spec_path = path.with_suffix(".spec.json")
            if path.stem in seen or not spec_path.is_file():
                continue
            spec = scenarios.read(spec_path)
            if spec.get("city") == city:
                seen.add(path.stem)
                out.append({"id": path.stem, "name": spec.get("name") or path.stem, "source": source,
                            "saved": path.stat().st_mtime})
    return out


def scenario_map(path):
    """Map data for a saved scenario, in the city-file shape the main map reads; stored when it was solved."""
    stored = path.with_name(path.stem + ".map.json")
    if stored.is_file():
        return scenarios.read(stored)
    case, out = solved(path.stem)
    data = map_data(case, out, scenarios.read(path.with_suffix(".spec.json")) if path.with_suffix(".spec.json").is_file() else {})
    if path.parent == SAVED:
        scenarios.write(stored, data)
    return data


def map_data(case, out, spec, shape=None):
    """view() plus what a city scenario carries on the main map: its name, weather and city."""
    data = view(case, out, shape=shape if shape is not None else scenarios.road_shapes(case))
    weather = spec.get("weather", {})
    data["scenario"] = {"name": case.get("name") or case["id"], "id": case["id"],
                        "weather": weather.get("preset", "clear") if weather.get("mode") == "preset" else "clear"}
    city_file = WEB / "cities" / f"{case.get('city')}.json"
    if city_file.is_file():
        city = json.loads(city_file.read_text(encoding="utf-8"))
        data["city"] = city["city"]
        # streets closed from minute 0 are left out of the case; the map still shows them as closed from the start
        names = {c["street"] for c in spec.get("closures", []) if c.get("at_minute") == 0 and c.get("street")}
        data["closures"] = [{"t": 0, "street": st["name"], "coords": st["path"]}
                            for st in city["streets"] if st["name"] in names] + data["closures"]
    return data


def solve_known(case_id):
    return json.dumps(view(*solved(case_id)), ensure_ascii=False)


def bench_payload(case, out):
    """Everything bench.html shows, nothing else."""
    res = dict(out["result"])
    res.pop("final_stock", None)
    g = out["greedy_result"]
    return {
        "case": case,
        "xy": {k: list(v) for k, v in coords(case).items()},
        "method": out["method"], "runtime_ms": round(out["runtime_ms"]),
        "ours": res,
        "greedy": {**metrics(g), "vehicle_minutes": g["vehicle_minutes"]},
        "solution": out["solution"],
    }


def bench_known(case_id):
    return json.dumps(bench_payload(*solved(case_id)), ensure_ascii=False)


def bench_upload(case):
    bench.B.validate_case(case)
    return bench_payload(case, bench.solve(case))


def replan_request(body):
    """POST /api/replan: re-plan the current solution of a case after a road closes at `minute`."""
    if body.get("case_id"):
        case, out = solved(body["case_id"])
        solution = body.get("solution") or out["solution"]
    else:
        case = body["case"]
        bench.B.validate_case(case)
        solution = body.get("solution") or bench.solve(case)["solution"]
    minute = float(body["minute"])
    if not 0 <= minute < case["deadline_minutes"]:
        raise ValueError("The minute must be within the service window")
    edge_ids = body["edge_ids"]
    if not isinstance(edge_ids, list):
        raise ValueError("edge_ids must be a list of road ids")
    out = live.replan(case, solution, minute, edge_ids)
    res = dict(out.pop("result"))
    res.pop("final_stock", None)
    out["ours"] = res
    return out


@lru_cache(maxsize=8)
def preset_case(preset_id):
    """Case and plan behind a city preset (written by mockup/build_scenarios.py)."""
    scenarios.slug(preset_id)
    path = WEB / "cities" / "scenarios" / f"{preset_id}.case.json"
    if not path.is_file():
        raise ValueError("This city scenario was built before re-planning existed: rebuild it with "
                         f"python3 -B -m mockup.build_scenarios {preset_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def street_edges(case):
    """Road ids per street line on the map, in the order view() draws them (one line per road pair)."""
    out, at = [], {}
    for e in case["edges"]:
        key = tuple(sorted((e["from"], e["to"])))
        if key not in at:
            at[key] = len(out)
            out.append([])
        out[at[key]].append(e["id"])
    return out


@lru_cache(maxsize=16)
def solved_for(kind, sid, period):
    """Our plan for a scenario with the travel times of another time of day (same stations, vans and deadline)."""
    base = preset_case(sid)["case"] if kind == "preset" else solved(sid)[0]
    # the window of that time of day (the course caps the deadline at the start of the next period)
    case = dict(base, period=period, deadline_minutes=min(base["deadline_minutes"], bench.B.WINDOWS[period]))
    case.pop("start_seconds", None)        # the clock starts with that period, not at the scenario's own time
    if kind == "preset" and period in preset_case(sid).get("solutions", {}):
        return case, preset_case(sid)["solutions"][period]
    return case, scenarios.solve(case)["solution"]


def map_replan(body):
    """POST /api/replan-map: close streets on the city map one after another and re-plan after each.
    With `period`, the plan is first solved for that time of day's traffic."""
    import time as _t
    src, closures = body["source"], body.get("closures") or []
    kind, sid, period = src["kind"], src["id"], body.get("period")
    if not isinstance(closures, list) or len(closures) > 20 or (not closures and not period):
        raise ValueError("Send up to 20 closures, or a time of day")
    if period is not None and period not in PERIODS:
        raise ValueError("Unknown time of day")
    t0 = _t.perf_counter()
    if kind == "preset":
        stored = preset_case(sid)
        case, solution = stored["case"], stored["solution"]
        city = json.loads((WEB / "cities" / f"{stored['slug']}.json").read_text(encoding="utf-8"))["city"]

        def render(c, o):
            data = view(c, o, geographic=True)
            data.pop("bench")
            data.update(city=city, scenario=stored["scenario"])
            return data
    elif kind in ("scenario", "case"):
        case, base = solved(sid)
        solution = base["solution"]
        spec_path = case_path(sid).with_suffix(".spec.json")
        if kind == "scenario":
            spec = scenarios.read(spec_path) if spec_path.is_file() else {}
            render = lambda c, o: map_data(c, o, spec)
        else:
            render = view
    else:
        raise ValueError("Unknown source")
    if period and period != case["period"]:
        case, solution = solved_for(kind, sid, period)
    lines = street_edges(case)
    by_id = {e["id"]: e for e in case["edges"]}
    log, first = [], None
    with scenarios.limits_for(case):
        result = bench.B.evaluate(case, solution)
        first = metrics(result) | {"vehicle_minutes": result["vehicle_minutes"]}
        for c in sorted(closures, key=lambda c: float(c["minute"])):
            street = c["street"]
            if type(street) is not int or not 0 <= street < len(lines):
                raise ValueError("Unknown street")
            ids = lines[street]
            out = live.replan(case, solution, float(c["minute"]), ids)
            e = by_id[ids[0]]
            log.append({"t": round(float(c["minute"]) * 60, 2), "minute": float(c["minute"]), "street": street,
                        "name": e.get("name") or "Unnamed road", "edge_ids": ids,
                        "before": out["before"], "after": out["after"],
                        "vans": [{"id": r["truck_id"], "detour": bool(r["closed_edge_ids"]), "reordered": r["reordered"]}
                                 for r in out["reroutes"]["reroutes"]]})
            case, solution, result = out["case"], out["solution"], out["result"]
    ms = round((_t.perf_counter() - t0) * 1000)
    data = render(case, {"result": result, "greedy_result": result, "method": "replan", "runtime_ms": ms,
                         "solution": solution})
    data["live"] = {"closures": log, "planned": first, "now": log[-1]["after"] if log else first, "ms": ms,
                    "period": case["period"]}
    return data


def set_summary():
    """Averages over complete solutions per table, difficulty and method from results/ours.csv."""
    path = ROOT / "results" / "ours.csv"
    if not path.is_file():
        return {"error": "no results/ours.csv — run python3 -m planner.bench run"}
    import csv
    import os
    import time as _t
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    groups = {}
    for r in rows:
        g = groups.setdefault((r["table"], r["difficulty"], r["method"]), [0, 0, 0.0, 0.0, 0])
        g[0] += 1
        if r["error"]:
            g[4] += 1
        elif r["complete"] == "True":
            g[1] += 1
            g[2] += float(r["distance_km"])
            g[3] += float(r["makespan_minutes"])
    table = [{"table": t, "difficulty": d, "method": m, "cases": g[0], "complete": g[1],
              "km": round(g[2] / max(1, g[1]), 2), "makespan": round(g[3] / max(1, g[1]), 1), "errors": g[4]}
             for (t, d, m), g in groups.items()]
    ours = {r["case_id"]: float(r["distance_km"]) for r in rows
            if r["table"] == "edge_ids" and r["method"] == "ours" and r["complete"] == "True"}
    base = {r["case_id"]: float(r["distance_km"]) for r in rows
            if r["table"] == "edge_ids" and r["method"] == "greedy" and r["complete"] == "True"}
    common = [c for c in ours if c in base]
    better = sum(ours[c] < base[c] - 1e-9 for c in common)
    worse = sum(ours[c] > base[c] + 1e-9 for c in common)
    return {"rows": table, "better": better, "equal": len(common) - better - worse, "worse": worse,
            "total": len(common), "updated": _t.strftime("%d.%m.%Y %H:%M", _t.localtime(os.path.getmtime(path)))}


def list_cases():
    out = []
    for p in sorted(CASES.glob("*.json")):
        name = p.stem
        diff = name.split("_")[0] if name.split("_")[0] in ("easy", "medium", "hard") else "edge"
        out.append({"id": name, "difficulty": diff})
    return out + [{"id": p.stem, "difficulty": "custom", "custom": True} for p in scenario_files(CUSTOM)]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(WEB), **kw)

    def _json(self, code, body):
        data = body.encode("utf-8") if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self):
        # the mockup changes often: the browser must not keep stale pages and city data
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/scenarios":
            return self._json(200, [{"id": p.stem, "custom": folder == CUSTOM}
                                    for folder in (SAVED, CUSTOM) for p in scenario_files(folder)])
        if url.path == "/api/city-scenarios":
            return self._json(200, city_scenarios(parse_qs(url.query).get("city", [""])[0]))
        if url.path in ("/api/scenario", "/api/scenario-map"):
            # /api/scenario: settings and map data (editor); /api/scenario-map: map data only (main map)
            try:
                path = case_path(parse_qs(url.query).get("id", [""])[0])
                if path.parent not in (SAVED, LIBRARY, CUSTOM):
                    raise FileNotFoundError(path.stem)
                data = scenario_map(path) if path.parent != CUSTOM else None
                if url.path == "/api/scenario-map":
                    return self._json(200, data) if data else self._json(404, {"error": "Not a city scenario"})
                spec_path = path.with_suffix(".spec.json")
                return self._json(200, {"id": path.stem, "source": "library" if path.parent == LIBRARY else "saved",
                                        "spec": scenarios.read(spec_path) if spec_path.is_file() else None, "map": data})
            except (ValueError, FileNotFoundError):
                return self._json(404, {"error": "Scenario not found"})
        if url.path == "/api/cases":
            return self._json(200, list_cases())
        if url.path == "/api/summary":
            return self._json(200, set_summary())
        if url.path in ("/api/solve", "/api/bench"):
            cid = parse_qs(url.query).get("case", [""])[0]
            try:
                return self._json(200, solve_known(cid) if url.path == "/api/solve" else bench_known(cid))
            except FileNotFoundError:
                return self._json(404, {"error": f"no scenario {cid}"})
            except (ValueError, KeyError, TypeError, ImportError, OSError) as e:
                return self._json(400, {"error": str(e)})
        return super().do_GET()

    def do_POST(self):
        route = urlparse(self.path).path
        if route not in ("/api/solve", "/api/bench", "/api/scenario", "/api/replan", "/api/replan-map"):
            return self._json(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_BODY:
            return self._json(413, {"error": "empty or too large file"})
        try:
            case = json.loads(self.rfile.read(n).decode("utf-8-sig"))
            if route == "/api/replan":
                return self._json(200, replan_request(case))
            if route == "/api/replan-map":
                return self._json(200, map_replan(case))
            if route == "/api/scenario":
                generated, report = scenarios.create(case)
                shape = report.pop("shape", {})
                try:
                    out = scenarios.solve(generated)
                except ValueError as e:
                    if "deadline" not in str(e):
                        raise
                    # the evaluator stops a van that runs past the window: say how much work there is
                    raise scenarios.deadline_error(generated) from e
                if not out["result"]["complete"]:
                    problem = scenarios.deadline_error(generated)
                    return self._json(422, {"error": str(problem), "problem": problem.payload(),
                                            "map": view(generated, out, shape=shape)})
                folder = CUSTOM if generated.get("custom") else SAVED
                if folder == SAVED and (generated["id"].startswith("custom_") or
                                        (CASES / f'{generated["id"]}.json').is_file()):
                    raise ValueError("Choose a scenario ID outside the course and custom namespaces")
                path = folder / (generated["id"] + ".json")
                scenarios.write(path.with_suffix(".spec.json"), case)
                scenarios.write(path, generated)
                data = map_data(generated, out, case, shape)
                if folder == SAVED:
                    scenarios.write(path.with_name(path.stem + ".map.json"), data)
                solved.cache_clear()
                return self._json(200, {"case": generated, "map": data,
                                        "solution": out["solution"], "report": report})
            return self._json(200, solve_view(case) if route == "/api/solve" else bench_upload(case))
        except scenarios.ScenarioError as e:
            return self._json(400, {"error": str(e), "problem": e.payload()})
        except (ValueError, KeyError, TypeError) as e:
            if route in ("/api/replan", "/api/replan-map"):
                return self._json(400, {"error": str(e) if isinstance(e, ValueError) else f"missing or wrong field: {e}"})
            return self._json(400, {"error": f"invalid scenario: {e}"})

    def do_DELETE(self):
        """Delete a scenario saved by the editor (scenarios/saved only; the repo library is not touched)."""
        url = urlparse(self.path)
        if url.path != "/api/scenario":
            return self._json(404, {"error": "not found"})
        try:
            cid = parse_qs(url.query).get("id", [""])[0]
            scenarios.slug(cid)
        except ValueError:
            return self._json(400, {"error": "Invalid scenario id"})
        files = [SAVED / f"{cid}{ext}" for ext in (".json", ".spec.json", ".map.json")]
        if not files[0].is_file():
            in_library = (LIBRARY / f"{cid}.json").is_file()
            return self._json(403 if in_library else 404, {"error": "Scenarios in the repo library are deleted in git, not here"
                                                           if in_library else "Scenario not found"})
        for f in files:
            f.unlink(missing_ok=True)
        solved.cache_clear()
        return self._json(200, {"deleted": cid})

    def log_message(self, fmt, *args):
        if args and "/api/" in str(args[0]):
            super().log_message(fmt, *args)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"http://localhost:{a.port}  (Ctrl+C to stop)")
    srv.serve_forever()


if __name__ == "__main__":
    main()
