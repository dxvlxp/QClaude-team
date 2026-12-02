"""Rebuild the city map presets with python -B -m mockup.build_scenarios [preset-id ...]."""

from html import escape
from itertools import pairwise
import json
import math
from pathlib import Path

from server import PERIODS, bench, view

CITIES = Path(__file__).resolve().parent / "cities"
OUT = CITIES / "scenarios"
TRAFFIC = {
    "major": (1.9, 1.4, 2.1, 1.05),
    "medium": (1.5, 1.25, 1.6, 1),
    "minor": (1.15, 1.1, 1.2, 1),
}

# Each stop specifies a city zone (index or explicit point), initial stock and target.
PRESETS = [
    # the Kazan default: within the course limits (150–200 scooters, 2–5 vans), real city zones, night before the morning
    ("kazan", "kazan-night", "Night rebalancing · 180 scooters, 4 vans", "night", 4, "clear", [
        (24, 4, 26), (15, 3, 21), (34, 16, 4), (42, 15, 4), (7, 4, 19), (13, 4, 18), (16, 4, 19),
        (32, 10, 1), (50, 11, 2), (52, 11, 2), (4, 3, 13), (36, 11, 4), (39, 13, 6), (46, 12, 5),
        (53, 11, 4), (0, 3, 12), (30, 12, 6), (35, 10, 4), (40, 12, 5), (43, 11, 5),
    ]),
    ("kazan", "munir-concert", "Munir Concert", "evening", 5, "clear", [
        (("Kazan Arena", 49.1610, 55.8205), 0, 160),
        (("Yamasheva Avenue", 49.1200, 55.8270), 60, 0),
        (("Kozya Sloboda Metro", 49.0980, 55.8170), 50, 0),
        (("Kazan Federal University", 49.1215, 55.7905), 50, 0),
    ]),
    ("yoshkar-ola", "rainy-morning", "Rainy Morning", "morning", 3, "rain", [
        (6, 50, 30), (10, 45, 25), (8, 35, 55), (19, 30, 50),
    ]),
    ("nizhnekamsk", "commuter-rush", "Morning Commute", "morning", 3, "clear", [
        (0, 46, 22), (5, 44, 28), (10, 25, 55), (7, 35, 45),
    ]),
    ("almetyevsk", "park-afternoon", "Afternoon at the Park", "daytime", 3, "clear", [
        (2, 46, 30), (5, 44, 28), (7, 30, 52), (8, 30, 40),
    ]),
    ("elabuga", "campus-morning", "Campus Morning", "morning", 2, "clear", [
        (1, 44, 30), (2, 44, 36), (9, 32, 50), (3, 30, 34),
    ]),
    ("baltasi", "snowy-school-morning", "Snowy School Morning", "morning", 2, "snow", [
        (1, 52, 44), (4, 51, 45), (2, 47, 61),
    ]),
]


def graph_from_map(city, weather, slow_street):
    """Approximate the cached street geometry as a bidirectional road graph."""
    lon, lat = city["center"]
    scale = math.cos(math.radians(lat)) * 111.32
    nodes, ids, roads = [], {}, {}

    def node(point):
        key = tuple(point)
        if key not in ids:
            x, y = point
            ids[key] = str(len(nodes))
            nodes.append(dict(id=ids[key], lon=x, lat=y, x_km=(x-lon)*scale, y_km=(y-lat)*110.54))
        return ids[key]

    weather_factor = {"clear": 1, "rain": 1.15, "snow": 1.30}[weather]
    for street in city["streets"]:
        cls, name = street["cls"], street["name"]
        speed = {"major": 48, "medium": 34, "minor": 24}.get(cls, 24)
        congestion = 1.35 if name == slow_street else 1
        for left, right in pairwise(street["path"]):
            if left == right:
                continue
            a, b = node(left), node(right)
            km = math.hypot((left[0]-right[0])*scale, (left[1]-right[1])*110.54)
            minutes = {p: round(km*60/speed*factor*weather_factor*congestion, 6)
                       for p, factor in zip(PERIODS, TRAFFIC.get(cls, TRAFFIC["minor"]))}
            for source, target in ((a, b), (b, a)):
                eid = f"road_{source}_{target}"
                roads.setdefault(eid, dict(id=eid, name=escape(name), distance_km=km,
                                           travel_minutes=minutes, **{"from": source, "to": target, "class": cls}))
    return nodes, list(roads.values())


def build(preset):
    slug, key, title, period, fleet, weather, stops = preset
    city = json.loads((CITIES / f"{slug}.json").read_text(encoding="utf-8"))
    slow_street = "Komsomolskaya Street" if key == "rainy-morning" else None
    nodes, edges = graph_from_map(city, weather, slow_street)
    stations = []
    for i, (place, stock, target) in enumerate(stops):
        if isinstance(place, int):
            zone = city["zones"][place]
            name, (lon, lat), kind = zone["name"], zone["pos"], zone["type"]
        else:
            name, lon, lat = place
            kind = "leisure" if i == 0 else "business"
        n = min(nodes, key=lambda n: ((n["lon"]-lon)*0.56)**2 + (n["lat"]-lat)**2)
        stations.append(dict(id=f"s{i}", node_id=n["id"], name=escape(name), kind=kind,
                             available=stock, target=target))
    terminals = [s["node_id"] for s in stations]
    assert len(set(terminals)) == len(stations)
    trucks = [dict(id=f"V{i+1}", start_node_id=terminals[(i+1) % len(terminals)],
                   initial_load=0, capacity=10) for i in range(fleet)]
    closure = {"road_2105_2104", "road_2104_2105"} if slow_street else set()
    events = [dict(at_minute=9.05, edge_ids=sorted(closure))] if closure else []
    case = dict(version=2, id=key, period=period, difficulty="easy", deadline_minutes=bench.B.WINDOWS[period],
                distance_model="weighted_graph", day_type="weekday",
                nodes=nodes, edges=edges, stations=stations, trucks=trucks, events=events)
    graph = bench.B.RoadGraph(case)
    keep = set(closure)
    for closed in (frozenset(), frozenset(closure)):
        for start in terminals:
            for end in terminals:
                path = graph.path(start, end, closed)
                if path is None:
                    raise ValueError(f"{key}: disconnected stops ({start}, {end})")
                keep.update(path[0])
                # a second path that avoids the first one's roads: a street closed on the map always leaves a detour
                if start < end and not closed:
                    other = graph.path(start, end, frozenset(path[0]))
                    if other:
                        keep.update(other[0])
    case["edges"] = [e for e in edges if e["id"] in keep]
    used = {n for e in case["edges"] for n in (e["from"], e["to"])}
    case["nodes"] = [n for n in nodes if n["id"] in used]
    bench.B.validate_case(case)
    out = bench.solve(case)
    if not out["result"]["complete"]:
        raise ValueError(f"{key}: incomplete route plan")
    payload = view(case, out, geographic=True)
    payload.pop("bench")
    payload.update(city=city["city"], scenario={"name": title, "weather": weather})
    print(key, payload["metrics"])
    # the case and plan behind the map: the server re-plans from them when a street is closed on the map
    # and our plans for the other times of day: switching traffic on the map shows a plan made for it
    solutions = {period: out["solution"]}
    for other in PERIODS:
        if other != period:
            alt = bench.solve(dict(case, period=other, deadline_minutes=bench.B.WINDOWS[other]))
            print(f"  {other}: {alt['result']['distance_km']:.2f} km, makespan {alt['result']['makespan_minutes']:.1f} min")
            solutions[other] = alt["solution"]
    (OUT / f"{key}.case.json").write_text(json.dumps({"case": case, "solution": out["solution"], "solutions": solutions,
                                                      "slug": slug, "scenario": payload["scenario"]}, ensure_ascii=False),
                                          encoding="utf-8")
    return slug, {"id": key, "name": title, "file": f"cities/scenarios/{key}.json"}, payload


DEFAULTS = {"kazan-night"}      # opens when the city is picked without a scenario (instead of the illustrative demo)


def main(only=()):
    """Rebuild every preset, or only the ids given on the command line (the manifest lists all of them)."""
    OUT.mkdir(exist_ok=True)
    manifest = {}
    for preset in PRESETS:
        slug, key, title = preset[:3]
        if only and key not in only:
            entry = {"id": key, "name": title, "file": f"cities/scenarios/{key}.json"}
        else:
            slug, entry, payload = build(preset)
            (OUT / f'{entry["id"]}.json').write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        if key in DEFAULTS:
            entry["default"] = True
        manifest.setdefault(slug, []).append(entry)
    (OUT / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import sys
    main(tuple(sys.argv[1:]))
