"""Generate deterministic Case v2 scenarios from JSON settings."""
import argparse
from collections import defaultdict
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
    return nodes, edges, [], None


def city_graph(city):
    """Use the existing OSM loaders at generation time only."""
    import sys
    sys.path.insert(0, str(ROOT / "mockup"))
    import build_city
    import build_data

    if city not in build_city.CITIES:
        raise ValueError("Unknown city")
    cfg = build_city.CITIES[city]
    place = cfg[1]
    graph = build_data.load_graph(place)
    lon, lat = graph.nodes[next(iter(graph.nodes))]["pos"]
    scale = math.cos(math.radians(lat)) * 111.32
    nodes = []
    for node, data in graph.nodes(data=True):
        x, y = data["pos"]
        nodes.append({"id": str(node), "x_km": (x-lon)*scale, "y_km": (y-lat)*110.54, "lon": x, "lat": y})
    edges = [(str(a), str(b), d["length"]/1000, d["tt"]/d["jam"][build_data.PLAN_SLOT]/60,
              d["cls"], f"{a}_{b}", d["name"]) for a, b, d in graph.edges(data=True) if a != b]
    cached = ROOT / "mockup" / "cities" / f"{city}.json"
    points = []
    if cached.is_file():
        points = [{"name": z["name"], "lon": z["pos"][0], "lat": z["pos"][1], "type": z["type"]}
                  for z in read(cached)["zones"]]
    else:
        points = [{**p, "type": p["kind"]} for p in build_city.candidates(place)]
    return nodes, edges, points, [lon, lat]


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
        if len(manual) > count or not all(add(point) for point in manual):
            raise ValueError("Manual points must map to distinct intersections and fit the zone count")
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
    if source not in ("grid", "osm", "manual", "mixed") or len(picked) != count:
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


def fleet(settings, nodes, parked, rng):
    count, capacity = settings.get("count", 3), settings.get("capacity", 10)
    starts = settings.get("starts", "spread")
    if type(count) is not int or not 2 <= count <= 5 or capacity != 10:
        raise ValueError("Use 2–5 empty vans with capacity 10")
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
    outgoing, incoming = defaultdict(list), defaultdict(list)
    for edge in edges:
        if edge["id"] not in blocked:
            outgoing[edge["from"]].append(edge["to"])
            incoming[edge["to"]].append(edge["from"])
    for links in (outgoing, incoming):
        seen = {terminals[0]}
        todo = list(seen)
        while todo:
            for n in links[todo.pop()]:
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        if not set(terminals) <= seen:
            return False
    return True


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
    nodes, raw, points, center = city_graph(slug(city)) if city else grid(spec.get("grid", {}))
    total = spec.get("scooters", {}).get("total", 180)
    if type(total) is not int or not 150 <= total <= 200:
        raise ValueError("Case v2 requires 150–200 scooters")
    parking = stations(spec, nodes, points, rng, period, total)
    by_id = {n["id"]: n for n in nodes}
    trucks = fleet(spec.get("vans", {}), nodes, [by_id[p["node_id"]] for p in parking], rng)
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
        case["edges"].append({"id": eid, "from": a, "to": b, "distance_km": km, "travel_minutes": weights})
        names[name.casefold()].append(eid)
    terminals = [p["node_id"] for p in parking] + [t["start_node_id"] for t in trucks]
    blocked = set()
    for event in sorted(spec.get("closures", []), key=lambda e: e["at_minute"]):
        ids = event.get("edge_ids") or names.get(event.get("street", "").casefold()) if not event.get("random") else None
        if event.get("random"):
            candidates = sorted(e["id"] for e in case["edges"] if e["id"] not in blocked)
            rng.shuffle(candidates)
            ids = next(([e] for e in candidates if reachable(case["edges"], terminals, blocked | {e})), None)
        if not ids:
            raise ValueError("Closure does not identify an available road")
        blocked.update(ids)
        case["events"].append({"at_minute": event["at_minute"], "edge_ids": sorted(ids)})
    if not reachable(case["edges"], terminals, blocked):
        raise ValueError("Closures disconnect parking zones or van starts")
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
    benchmark.validate_case(case)
    ignored = sorted(k for k in spec if k not in {"version","id","name","mode","period","seed","city","grid",
                      "zones","scooters","vans","traffic","weather","closures","deadline_minutes","difficulty"})
    if mode == "benchmark":
        ignored.extend(f"scooters.{k}" for k in sorted(spec.get("scooters", {})) if k not in ("total","imbalance"))
        if weather_mode == "forecast":
            ignored.append("weather changes after departure")
    return case, {"ignored": ignored if mode == "benchmark" else [], "center": center}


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
    from planner import bench
    result = bench.solve(case)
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
