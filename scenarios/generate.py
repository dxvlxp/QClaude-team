"""Generate deterministic Case v2 scenarios from JSON settings."""
import argparse
from collections import defaultdict
import contextlib
import contextvars
from functools import lru_cache
import json
import math
from pathlib import Path
import random
import re

from benchmarks_v2 import benchmark

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "qclaude-scenario-generator"
KINDS = ("residential", "transit", "business", "leisure")
WEIGHTS = ((6, 4, 1, 1), (1, 2, 6, 5), (2, 6, 4, 6), (6, 1, 1, 1))
PERIODS = benchmark.PERIODS
SPEED = {"major": 48, "medium": 34, "minor": 24}      # km/h on a free road, as in mockup/build_scenarios.py
# The course rules (benchmarks_v2) allow 150–200 scooters and 2–5 vans. Scenarios made for the map ("map" mode)
# may be bigger; "benchmark" mode keeps the course rules so its files stay valid course cases.
EDITOR_SCOOTERS, EDITOR_VANS = (1, 1000), (2, 15)
COURSE_VALIDATE = benchmark.validate_case      # kept before solve() wraps it


class ScenarioError(ValueError):
    """A problem with the settings, told for a person: what is wrong, why, what to do, and where on the map.

    focus: {"points": [[lon, lat], …], "streets": [name, …]} — what the editor highlights."""
    def __init__(self, title, detail="", hint="", focus=None):
        super().__init__(" ".join(x for x in (title + ".", detail, hint) if x))
        self.title, self.detail, self.hint, self.focus = title, detail, hint, focus or {}

    def payload(self):
        return {"title": self.title, "detail": self.detail, "hint": self.hint, "focus": self.focus}


def quoted(names, most=4):
    names = list(dict.fromkeys(names))
    text = ", ".join(f"“{n}”" for n in names[:most])
    return text + (f" and {len(names) - most} more" if len(names) > most else "")


def slug(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", value):
        raise ValueError("Use a lowercase scenario ID with letters, digits, underscores or hyphens")
    return value


def grid(settings):
    w, h, step = settings.get("width", 4), settings.get("height", 3), settings.get("step_km", 0.65)
    if type(w) is not int or type(h) is not int or not 2 <= w <= 12 or not 2 <= h <= 12:
        raise ValueError("Grid dimensions must be integers between 2 and 12")
    benchmark.positive(step, "Grid spacing")
    nodes = [{"id": f"n{x}_{y}", "x_km": x * step, "y_km": y * step}
             for y in range(h) for x in range(w)]
    edges = []
    for y in range(h):
        for x in range(w):
            for nx, ny in ((x + 1, y), (x, y + 1)):
                if nx >= w or ny >= h:
                    continue
                a, b = f"n{x}_{y}", f"n{nx}_{ny}"
                for u, v in ((a, b), (b, a)):
                    edges.append((u, v, step, step / 36 * 60, "major" if y == ny else "minor", f"{u}_{v}", ""))
    return nodes, edges, [], None, {}


@lru_cache(maxsize=8)
def city_graph(city):
    """Road graph from the map's own street file (mockup/cities/<city>.json), no OSMnx needed.

    Street pieces end at intersections, so their end points are the nodes and each piece is a road both ways.
    Only the biggest connected part is kept, so every zone can be reached. Also returns each road's shape for drawing."""
    path = ROOT / "mockup" / "cities" / f"{city}.json"
    if not path.is_file():
        raise ValueError("Unknown city")
    data = read(path)
    lon, lat = data["center"]
    scale = math.cos(math.radians(lat)) * 111.32
    ids, coords, pieces, seen = {}, [], [], set()

    def node(point):
        key = (round(point[0], 7), round(point[1], 7))
        if key not in ids:
            ids[key] = len(coords)
            coords.append(key)
        return ids[key]

    for i, street in enumerate(data["streets"]):
        line = street["path"]
        if len(line) < 2:
            continue
        a, b = node(line[0]), node(line[-1])
        km = sum(math.hypot((p[0]-q[0])*scale, (p[1]-q[1])*110.54) for p, q in zip(line, line[1:]))
        key = (min(a, b), max(a, b), round(km, 4))
        if a == b or km <= 0 or key in seen:
            continue
        seen.add(key)
        pieces.append((i, a, b, km, street))
    # the biggest connected part
    links = defaultdict(list)
    for _, a, b, _, _ in pieces:
        links[a].append(b)
        links[b].append(a)
    best = set()
    left = set(links)
    while left:
        part, todo = set(), [left.pop()]
        while todo:
            n = todo.pop()
            if n not in part:
                part.add(n)
                todo.extend(links[n])
        left -= part
        best = max(best, part, key=len)
    nodes = [{"id": f"n{n}", "x_km": round((coords[n][0]-lon)*scale, 6), "y_km": round((coords[n][1]-lat)*110.54, 6),
              "lon": coords[n][0], "lat": coords[n][1]} for n in sorted(best)]
    edges, shape = [], {}
    for i, a, b, km, street in pieces:
        if a not in best:
            continue
        cls = street["cls"] if street["cls"] in SPEED else "minor"
        name = "" if street["name"] in ("", "Unnamed Street") else street["name"]
        for u, v, way, line in ((a, b, "f", street["path"]), (b, a, "b", street["path"][::-1])):
            eid = f"s{i}{way}"
            edges.append((f"n{u}", f"n{v}", round(km, 6), km * 60 / SPEED[cls], cls, eid, name))
            shape[eid] = line
    points = [{"name": z["name"], "lon": z["pos"][0], "lat": z["pos"][1], "type": z["type"]} for z in data["zones"]]
    return nodes, edges, points, [lon, lat], shape


def locate(point, nodes):
    if "node_id" in point:
        return next((n for n in nodes if n["id"] == point["node_id"]), None)
    if "lat" in point and "lon" in point and "lat" in nodes[0]:
        x, y = point["lon"], point["lat"]
        return min(nodes, key=lambda n: (n["lon"]-x)**2 * math.cos(math.radians(y))**2 + (n["lat"]-y)**2)
    if "x_km" in point and "y_km" in point:
        return min(nodes, key=lambda n: math.hypot(n["x_km"]-point["x_km"], n["y_km"]-point["y_km"]))
    return None


def stations(spec, nodes, city_points, rng, period, total):
    settings = spec.get("zones", {})
    source = settings.get("source", "osm" if spec.get("city") else "grid")
    manual = settings.get("points", [])
    count = settings.get("count", len(manual) if source == "manual" else 8)
    if type(count) is not int or not 2 <= count <= min(len(nodes), 80):
        raise ValueError("Invalid parking zone count")
    picked = []
    used = set()

    def add(point):
        n = locate(point, nodes)
        if n is None or n["id"] in used:
            return False
        picked.append((n, point))
        used.add(n["id"])
        return True

    if source in ("manual", "mixed"):
        if len(manual) > count:
            raise ValueError("Manual points must map to distinct intersections and fit the zone count")
        for point in manual:
            if not add(point):
                n = locate(point, nodes)
                other = next((q for m, q in picked if n and m["id"] == n["id"]), None)
                if not other:
                    raise ScenarioError(f"Zone “{point.get('name', '?')}” is not near a road")
                where = [[q["lon"], q["lat"]] for q in (other, point) if "lon" in q]
                raise ScenarioError(f"Zones “{other.get('name', '?')}” and “{point.get('name', '?')}” share one crossing",
                                    "Each zone is served at its nearest road crossing, and these two zones have the same one.",
                                    "Drag one of them further along the street, or delete one.", {"points": where})
    if source != "manual":
        candidates = list(city_points) if source in ("osm", "mixed") and spec.get("city") else [{"node_id": n["id"]} for n in nodes]
        rng.shuffle(candidates)
        spacing = settings.get("min_distance_m", 0) / 1000
        for p in candidates:
            if len(picked) == count:
                break
            n = locate(p, nodes)
            if n and all(math.hypot(n["x_km"]-other["x_km"], n["y_km"]-other["y_km"]) >= spacing for other, _ in picked):
                add(p)
    if source not in ("grid", "osm", "manual", "mixed"):
        raise ValueError("Unknown zone source")
    if len(picked) != count:
        if source == "osm" and spec.get("city"):
            raise ScenarioError(f"The city has only {len(picked)} parking spots", f"The settings ask for {count} zones.",
                                f"Lower Parking zones to {len(picked)}, or switch Zones to “On the map” and place more yourself.")
        raise ValueError("Not enough parking zones. Check the source, spacing and city cache")

    kinds = [point.get("type", KINDS[i % 4]) for i, (_, point) in enumerate(picked)]
    weights = WEIGHTS[(PERIODS.index(period) + 1) % 4]
    aliases = {"park": "leisure", "hub": "transit", "university": "business", "mall": "business", "nightlife": "leisure"}
    target = allocate(picked, "target", total, rng, [dict(zip(KINDS, weights)).get(aliases.get(k,k), 1) for k in kinds])
    if any("current" in p for _, p in picked):
        current = allocate(picked, "current", total, rng, [1] * count)
    else:
        fraction = spec.get("scooters", {}).get("imbalance", .25)
        if not isinstance(fraction, (int, float)) or not 0 <= fraction <= 1:
            raise ValueError("Imbalance must be between 0 and 1")
        current = target.copy()
        donors = sorted(range(count), key=target.__getitem__, reverse=True)
        receiver = donors.pop()
        amount = round(total * fraction)
        if amount > sum(target[i] for i in donors):
            raise ValueError("Requested imbalance exceeds the available donor stock")
        for _ in range(amount):
            i = rng.choice([d for d in donors if current[d]])
            current[i] -= 1
            current[receiver] += 1
    return [{"id": f"z{i+1:02}", "node_id": node["id"], "name": p.get("name") or f"Zone {i+1}",
             "kind": kinds[i], "available": current[i], "target": target[i]} for i, (node,p) in enumerate(picked)]


def allocate(points, key, total, rng, weights):
    result = [p.get(key, 0) for _, p in points]
    for n in result:
        benchmark.integer(n, key)
    free = [i for i, (_, p) in enumerate(points) if key not in p]
    remaining = total - sum(result)
    if remaining < 0 or (remaining and not free):
        raise ValueError(f"{key} totals do not match scooter stock")
    for i in rng.choices(free, weights=[weights[i] for i in free], k=remaining) if remaining else ():
        result[i] += 1
    return result


def fleet(settings, nodes, parked, rng, most=5):
    count, capacity = settings.get("count", 3), settings.get("capacity", 10)
    starts = settings.get("starts", "spread")
    if type(count) is not int or not 2 <= count <= most or capacity != 10:
        raise ScenarioError(f"Use 2–{most} empty vans with capacity 10", f"The settings ask for {count} vans.",
                            "Change the number of vans, or remove van starts on the map.")
    if starts == "depot":
        locations = [parked[0]] * count
    elif starts == "spread":
        locations = [rng.choice(parked)]
        while len(locations) < count:
            candidates = [n for n in parked if n not in locations] or [n for n in nodes if n not in locations]
            locations.append(max(candidates, key=lambda n: min(math.hypot(n["x_km"]-p["x_km"], n["y_km"]-p["y_km"]) for p in locations)))
    elif isinstance(starts, list) and len(starts) == count:
        locations = [locate(p if isinstance(p, dict) else {"lat": p[0], "lon": p[1]}, nodes) for p in starts]
        if None in locations:
            raise ValueError("Invalid van start")
    else:
        raise ValueError("Choose spread, depot or one start per van")
    return [{"id": f"v{i+1}", "start_node_id": n["id"], "capacity": 10, "initial_load": 0}
            for i, n in enumerate(locations)]


def reachable(edges, terminals, blocked):
    return not cut_off(edges, terminals, blocked)


def stranded(edges, terminals, blocked):
    """Terminals the vans cannot reach: measured from the terminal in the biggest group, not just the first one."""
    links = defaultdict(set)
    for e in edges:
        if e["id"] not in blocked:
            links[e["from"]].add(e["to"])
            links[e["to"]].add(e["from"])
    group, seen = {}, set()
    for t in terminals:
        if t in seen:
            continue
        part, todo = set(), [t]
        while todo:
            n = todo.pop()
            if n not in part:
                part.add(n)
                todo.extend(links[n] - part)
        seen |= part
        for u in terminals:
            if u in part:
                group[u] = t
    main = max(set(group.values()), key=lambda g: sum(1 for t in terminals if group[t] == g))
    return cut_off(edges, [main] + [t for t in terminals if t != main], blocked)


def closed_at(spec, names):
    """Road id -> (street name, minute it closes)."""
    out = {}
    for event in sorted(spec.get("closures", []), key=lambda e: e.get("at_minute", 0)):
        for eid in event.get("edge_ids") or names.get(str(event.get("street", "")).casefold(), []):
            out.setdefault(eid, (event.get("street") or eid, event.get("at_minute", 0)))
    return out


def cut_off_error(edges, cut, blocked, labels, by_id, closures):
    """Which zones or starts are stranded, and the closed streets around them."""
    links = defaultdict(set)
    for e in edges:
        if e["id"] not in blocked:
            links[e["from"]].add(e["to"])
            links[e["to"]].add(e["from"])
    island = set()
    for t in cut:
        todo = [t]
        while todo:
            n = todo.pop()
            if n not in island:
                island.add(n)
                todo.extend(links[n] - island)
    around = sorted({closures[e["id"]] for e in edges if e["id"] in blocked and e["id"] in closures
                     and (e["from"] in island or e["to"] in island)}, key=lambda c: (c[1], c[0]))
    names = [labels.get(n, n) for n in cut]
    zones = [n for n in names if not n.startswith("van ")]
    vans = [n for n in names if n.startswith("van ")]
    what = (f"Zone “{zones[0]}” is" if len(zones) == 1 and not vans else
            f"Van {vans[0][4:]} is" if len(vans) == 1 and not zones else f"{len(names)} places are")
    late = [c for c in around if c[1] > 0]
    detail = (f"The closed streets around it — {quoted([c[0] for c in around])} — leave no road in or out"
              + (f" (from minute {min(c[1] for c in late)})" if late else "") + "." if around else
              "No road connects it to the rest of the city once the streets are closed.")
    if len(names) > 1:
        detail = f"Cut off: {quoted(names)}. " + detail
    points = [[by_id[n]["lon"], by_id[n]["lat"]] for n in cut if "lon" in by_id[n]]
    return ScenarioError(f"{what} cut off by closures", detail,
                         "Reopen one of these streets (× in Street closures), or drag the pin to a street that stays open.",
                         {"points": points, "streets": [c[0] for c in around]})


def deadline_error(case):
    """The vans cannot finish in time: say how much work there is for how many vans."""
    need = sum(max(0, s["available"] - s["target"]) for s in case["stations"])
    vans, window = len(case["trucks"]), case["deadline_minutes"]
    trips = -(-need // 10)
    return ScenarioError(f"The vans cannot finish in {window // 60} h {window % 60:02d} min" if window % 60 else f"The vans cannot finish in {window // 60} h",
                         f"{need} scooters stand in the wrong zones: at least {trips} van loads of 10, "
                         f"about {-(-trips // vans)} per van for {vans} vans, plus the driving between zones.",
                         "Add vans, place their starts near the full zones, lower the imbalance or the scooters, "
                         "or pick a time of day with a longer window (day 7 h, night 9 h).")


def cut_off(edges, terminals, blocked):
    """Terminals that cannot reach the first terminal or cannot be reached from it."""
    outgoing, incoming = defaultdict(list), defaultdict(list)
    for edge in edges:
        if edge["id"] not in blocked:
            outgoing[edge["from"]].append(edge["to"])
            incoming[edge["to"]].append(edge["from"])
    missing = set()
    for links in (outgoing, incoming):
        seen = {terminals[0]}
        todo = list(seen)
        while todo:
            for n in links[todo.pop()]:
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        missing |= set(terminals) - seen
    return sorted(missing)


def create(spec):
    if spec.get("version", 1) != 1:
        raise ValueError("Expected scenario settings version 1")
    sid = slug(spec["id"])
    mode, period = spec.get("mode", "map"), spec.get("period", "night")
    if mode not in ("map", "benchmark") or period not in PERIODS:
        raise ValueError("Invalid mode or period")
    seed = spec.get("seed", 42)
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    rng = random.Random(seed)
    city = spec.get("city")
    nodes, raw, points, center, shape = city_graph(slug(city)) if city else grid(spec.get("grid", {}))
    nodes = [dict(n) for n in nodes]      # city_graph is cached: the case gets its own node dicts
    total = spec.get("scooters", {}).get("total", 180)
    lo, hi = EDITOR_SCOOTERS if mode == "map" else (150, 200)
    if type(total) is not int or not lo <= total <= hi:
        if mode != "map":
            raise ValueError("Case v2 requires 150–200 scooters")
        raise ScenarioError(f"Use {lo}–{hi} scooters", f"The zones hold {total} scooters now.",
                            "Change the scooters in the zones, or the total.")
    parking = stations(spec, nodes, points, rng, period, total)
    by_id = {n["id"]: n for n in nodes}
    trucks = fleet(spec.get("vans", {}), nodes, [by_id[p["node_id"]] for p in parking], rng,
                   EDITOR_VANS[1] if mode == "map" else 5)
    deadline = spec.get("deadline_minutes", benchmark.WINDOWS[period])
    traffic = spec.get("traffic", {})
    traffic_mode = traffic.get("mode", "model")
    weather = spec.get("weather", {})
    weather_mode = weather.get("mode", "clear")
    if traffic_mode not in ("off", "model", "custom") or weather_mode not in ("clear", "preset", "forecast"):
        raise ValueError("Invalid traffic or weather mode")
    kind = weather.get("preset", "rain")
    if weather_mode == "preset" and kind not in ("rain", "snow", "clear"):
        raise ValueError("Choose clear, rain or snow")
    if weather_mode == "forecast":
        cached = ROOT / "mockup" / "cities" / f"{city}.weather.json"
        if not city or not cached.is_file():
            raise ValueError("Forecast requires a cached city forecast")
        snapshot = read(cached)
        if weather.get("hour") not in snapshot["times"]:
            raise ValueError("Select an available forecast hour from the city cache")
        samples = snapshot["hours"][snapshot["times"].index(weather["hour"])]
    model = {"major": (1.9,1.4,2.1,1.05), "medium": (1.5,1.25,1.6,1), "minor": (1.15,1.1,1.2,1)}
    case = dict(version=2, id=("custom_" + sid.removeprefix("custom_")) if mode=="benchmark" else sid,
                name=spec.get("name", sid), difficulty=spec.get("difficulty", "easy"), period=period,
                day_type="weekday", deadline_minutes=deadline, synthetic=not city, distance_model="weighted_graph",
                nodes=nodes, edges=[], stations=parking, trucks=trucks, events=[], seed=seed)
    if mode == "benchmark":
        case.update(custom=True, source=SOURCE, generator_version=1, spec_id=sid)
    names = defaultdict(list)
    for a,b,km,minutes,cls,eid,name in raw:
        n, m = by_id[a], by_id[b]
        affected = weather.get("front_x_km", [-math.inf, math.inf])
        midpoint = (n["x_km"]+m["x_km"])/2
        edge_kind = kind if weather_mode == "preset" and affected[0] <= midpoint <= affected[1] else "clear"
        if weather_mode == "forecast":
            west,south,east,north = snapshot["bbox"]
            x = ((n["lon"]+m["lon"])/2-west)/(east-west)
            y = ((n["lat"]+m["lat"])/2-south)/(north-south)
            ix = min(snapshot["nx"]-1,max(0,round(x*(snapshot["nx"]-1))))
            iy = min(snapshot["ny"]-1,max(0,round(y*(snapshot["ny"]-1))))
            edge_kind = samples[iy*snapshot["nx"]+ix][0]
        slowdown = weather.get("slowdown", {}).get(edge_kind, {"rain": .15, "snow": .3}.get(edge_kind, 0))
        weights = {}
        for i,p in enumerate(PERIODS):
            factor = 1 if traffic_mode=="off" else model[cls][i] if traffic_mode=="model" else traffic.get("multipliers", {}).get(cls, {}).get(p, 1)
            benchmark.positive(factor, "Traffic multiplier")
            weights[p] = round(minutes * factor * (1+slowdown), 6)
        case["edges"].append({"id": eid, "from": a, "to": b, "distance_km": km, "travel_minutes": weights,
                              **({"name": name, "class": cls} if city and name else {"class": cls} if city else {})})
        if name:
            names[name.casefold()].append(eid)
    terminals = [p["node_id"] for p in parking] + [t["start_node_id"] for t in trucks]
    blocked, removed = set(), set()
    labels = {**{t["start_node_id"]: f"van {t['id'][1:]} start" for t in trucks}, **{p["node_id"]: p["name"] for p in parking}}
    for event in sorted(spec.get("closures", []), key=lambda e: e["at_minute"]):
        if type(event.get("at_minute")) not in (int, float) or not 0 <= event["at_minute"] < deadline:
            raise ScenarioError(f"“{event.get('street', 'A closure')}” closes too late",
                                f"A closure must start between minute 0 and minute {deadline - 1}: the vans have {deadline} minutes.",
                                "Set an earlier minute.", {"streets": [event["street"]] if event.get("street") else []})
        ids = event.get("edge_ids") or names.get(event.get("street", "").casefold()) if not event.get("random") else None
        if event.get("random"):
            candidates = sorted(e["id"] for e in case["edges"] if e["id"] not in blocked)
            rng.shuffle(candidates)
            ids = next(([e] for e in candidates if reachable(case["edges"], terminals, blocked | {e})), None)
        if not ids:
            if not event.get("street"):
                raise ValueError("Closure does not identify an available road")
            raise ScenarioError(f"No road named “{event['street']}” on the map",
                                "The vans only use the city's road graph, and no road there has this name.",
                                "Remove this closure and click the street on the map again.")
        ids = [i for i in ids if i not in blocked]       # a street closed twice: the later closure changes nothing
        if not ids:
            continue
        blocked.update(ids)
        if event["at_minute"] == 0:      # closed from the start: the roads are simply not there
            removed.update(ids)
        else:
            case["events"].append({"at_minute": event["at_minute"], "edge_ids": sorted(ids)})
    cut = stranded(case["edges"], terminals, blocked)
    if cut:
        raise cut_off_error(case["edges"], cut, blocked, labels, by_id, closed_at(spec, names))
    case["edges"] = [edge for edge in case["edges"] if edge["id"] not in removed]
    blocked -= removed
    if city:
        graph = benchmark.RoadGraph(case)
        keep = set(blocked)
        for exclusions in (frozenset(), frozenset(blocked)):
            for start in sorted(set(terminals)):
                for end in sorted(set(terminals) - {start}):
                    keep.update(graph.path(start, end, exclusions)[0])
        case["edges"] = [edge for edge in case["edges"] if edge["id"] in keep]
        used = set(terminals) | {n for e in case["edges"] for n in (e["from"], e["to"])}
        case["nodes"] = [node for node in nodes if node["id"] in used]
        case["city"] = city
    if mode == "map" and spec.get("start_clock") is not None:
        clock = spec["start_clock"]
        if not isinstance(clock, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock):
            raise ValueError("Start time must be HH:MM")
        hour, minute = map(int, clock.split(":"))
        case["start_seconds"] = hour * 3600 + minute * 60
    (validate_editor if mode == "map" else benchmark.validate_case)(case)
    ignored = sorted(k for k in spec if k not in {"version","id","name","mode","period","seed","city","grid",
                      "zones","scooters","vans","traffic","weather","closures","deadline_minutes","difficulty"})
    if mode == "benchmark":
        ignored.extend(f"scooters.{k}" for k in sorted(spec.get("scooters", {})) if k not in ("total","imbalance"))
        if weather_mode == "forecast":
            ignored.append("weather changes after departure")
    kept = {edge["id"] for edge in case["edges"]}
    return case, {"ignored": ignored if mode == "benchmark" else [], "center": center,
                  "shape": {eid: line for eid, line in shape.items() if eid in kept}}


def road_shapes(case):
    """Street shapes of a saved city scenario's roads, for drawing routes along the streets."""
    if not case.get("city"):
        return {}
    shape = city_graph(case["city"])[4]
    return {e["id"]: shape[e["id"]] for e in case["edges"] if e["id"] in shape}


def validate_editor(case):
    """The course checks (benchmarks_v2.benchmark.validate_case) with the editor's limits on scooters and vans."""
    lo, hi = EDITOR_SCOOTERS
    stations = case["stations"]
    stock = sum(s["available"] for s in stations)
    if not lo <= stock <= hi or stock != sum(s["target"] for s in stations):
        raise ValueError(f"Expected {lo}–{hi} scooters, and goals that add up to the scooters parked")
    if not EDITOR_VANS[0] <= len(case["trucks"]) <= EDITOR_VANS[1]:
        raise ValueError(f"Expected {EDITOR_VANS[0]}–{EDITOR_VANS[1]} vans")
    # the rest is the course check on a copy that fits its limits: 150 scooters at one zone, 2 vans
    probe = dict(case, trucks=case["trucks"][:2],
                 stations=[dict(s, available=150 if i == 0 else 0, target=150 if i == 0 else 0) for i, s in enumerate(stations)])
    COURSE_VALIDATE(probe)
    for s in stations:
        benchmark.integer(s["available"], "available")
        benchmark.integer(s["target"], "target")
    nodes = {n["id"] for n in case["nodes"]}
    for t in case["trucks"]:
        if t["start_node_id"] not in nodes or t["capacity"] != 10 or t["initial_load"] != 0:
            raise ValueError(f"{t['id']}: expected a valid start and an empty 10-scooter truck")


# The course evaluator and greedy check every case with the course limits. While an editor scenario is solved,
# they use validate_editor instead; course cases and other threads are not affected (a context variable).
_EDITOR = contextvars.ContextVar("editor_limits", default=False)


def _editor_aware(module):
    original = module.validate_case
    if getattr(original, "editor_aware", False):
        return

    def validate_case(case):
        return validate_editor(case) if _EDITOR.get() else original(case)
    validate_case.editor_aware = True
    module.validate_case = validate_case


@contextlib.contextmanager
def limits_for(case):
    """The evaluator and greedy check `case` with the editor's limits if it is an editor scenario, else the course's."""
    from planner import bench
    for module in (benchmark, bench.B):
        _editor_aware(module)
    # editor scenarios are the ones on a real city (course cases have no "city"); "custom" ones keep the course rules
    token = _EDITOR.set(bool(case.get("city")) and not case.get("custom"))
    try:
        yield
    finally:
        _EDITOR.reset(token)


def solve(case):
    """planner.bench.solve with the editor's limits for map scenarios; course rules for everything else."""
    from planner import bench
    with limits_for(case):
        return bench.solve(case)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    spec = read(args.settings)
    case, report = create(spec)
    result = solve(case)
    if not result["result"]["complete"]:
        parser.error("The planner could not complete this scenario within the deadline")
    output = args.output or ROOT / "scenarios" / ("benchmarks" if case.get("custom") else "saved") / (case["id"] + ".json")
    if (ROOT / "benchmarks_v2") in output.resolve().parents:
        parser.error("Course benchmark files are read-only")
    write(output, case)
    if case.get("custom"):
        write(output.with_suffix(".spec.json"), spec)
    print(json.dumps(report), file=sys.stderr)


if __name__ == "__main__":
    main()
