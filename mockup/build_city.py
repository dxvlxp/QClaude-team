"""Map data for a city: parking spots from OSM, scooters, vans, plan and accident -> mockup/cities/<slug>.json.

    .venv/bin/python mockup/build_city.py kazan
    .venv/bin/python mockup/build_city.py all

The scale is capped for page speed: at most 500 scooters per city.
Reference for Kazan: Whoosh ~4.9k scooters, ~1.4k parking spots (2025). We show a slice of
~500 scooters / 60 spots; smaller towns get fewer (an assumption, see docs/PROJECT.md).
The planner is the same mock greedy plan from build_data.py (not the benchmark solver).
Names from OSM are Russian / Tatar; translit.en() turns them into English when the file is written.
"""
import hashlib
import json
import math
import random
import sys
from pathlib import Path

import osmnx as ox
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data as bd  # noqa: E402
from translit import en, en_tree  # noqa: E402

OUT = Path(__file__).resolve().parent / "cities"

# slug: name, OSM place, population (≈, for reference), scooters, zones, vans, min distance between zones (m)
# The OSM place stays in Russian: it is the geocoder query and the OSM cache key, an English query may resolve differently.
CITIES = {
    "kazan":       ("Kazan",       "Казань, Россия",                       1_318_000, 500, 60, 8, 650),
    "yoshkar-ola": ("Yoshkar-Ola", "Йошкар-Ола, Марий Эл, Россия",           281_000, 170, 22, 4, 450),
    "nizhnekamsk": ("Nizhnekamsk", "Нижнекамск, Татарстан, Россия",          241_000, 150, 20, 3, 400),
    "almetyevsk":  ("Almetyevsk",  "Альметьевск, Татарстан, Россия",         159_000, 110, 15, 3, 400),
    "elabuga":     ("Yelabuga",    "Елабуга, Татарстан, Россия",              74_000,  70, 10, 2, 350),
    "baltasi":     ("Baltasi",     "Балтаси, Балтасинский район, Татарстан, Россия", 8_000, 30, 5, 2, 200),
}

# OSM points -> zone type (same types as in the demo scenario)
TAGS = {"railway": ["station", "halt"], "public_transport": ["station"],
        "amenity": ["bus_station", "university", "college", "marketplace", "cinema", "theatre", "school"],
        "shop": ["mall", "supermarket"], "leisure": ["park", "stadium"], "tourism": ["attraction", "museum"],
        "place": ["neighbourhood", "quarter", "suburb"]}
RULES = [("railway", {"station", "halt"}, "hub"), ("public_transport", {"station"}, "hub"),
         ("amenity", {"bus_station"}, "hub"), ("amenity", {"university", "college"}, "university"),
         ("shop", {"mall"}, "mall"), ("amenity", {"marketplace"}, "mall"), ("shop", {"supermarket"}, "business"),
         ("leisure", {"park", "stadium"}, "park"), ("tourism", {"attraction", "museum"}, "park"),
         ("amenity", {"cinema", "theatre"}, "nightlife"), ("amenity", {"school"}, "residential"),
         ("place", {"neighbourhood", "quarter", "suburb"}, "residential")]
QUOTA = {"residential": .34, "hub": .2, "park": .12, "business": .1, "mall": .08, "nightlife": .08, "university": .08}
TYPE_NAME = {"residential": "Residential Block", "hub": "Stop", "park": "Park", "business": "Store",
             "mall": "Mall", "nightlife": "Leisure", "university": "University"}
# the night before the morning: in the evening scooters were left at leisure spots, malls and offices; in the morning they are needed at homes and transit
CUR_W = {"nightlife": 1.8, "park": 1.5, "mall": 1.4, "business": 1.3, "university": 1.0, "hub": 1.0, "residential": .6}
TGT_W = {"residential": 1.6, "hub": 1.3, "university": 1.1, "business": .7, "mall": .6, "park": .5, "nightlife": .4}
VAN_COLORS = [[88, 86, 214], [48, 176, 199], [255, 45, 85], [175, 82, 222], [162, 132, 94],
              [0, 128, 128], [199, 90, 150], [100, 110, 130]]
SECTORS = ["East", "Northeast", "North", "Northwest", "West", "Southwest", "South", "Southeast"]


def h(x):
    return int(hashlib.md5(str(x).encode()).hexdigest()[:8], 16)


def metres(a, b):
    """a, b = (lon, lat)."""
    return math.hypot((a[0] - b[0]) * bd.M_LON, (a[1] - b[1]) * bd.M_LAT)


def kind_of(row):
    for key, vals, kind in RULES:
        v = row.get(key)
        if isinstance(v, str) and v in vals:
            return kind
    return None


def area(place):
    """The city boundary and a simplified version for queries: Overpass answers 413 to the detailed one."""
    poly = ox.geocode_to_gdf(place).geometry.iloc[0]
    # simplify, grow with a coarse buffer and simplify again, otherwise the rounded buffer corners add thousands of points
    return poly, poly.simplify(0.003).buffer(0.003, quad_segs=1).simplify(0.002)


def candidates(place):
    poly, rough = area(place)
    gdf = ox.features_from_polygon(rough, TAGS)
    gdf = gdf[gdf.geometry.centroid.within(poly.buffer(0.003))]
    out = []
    for idx, row in gdf.iterrows():
        kind = kind_of(row)
        if not kind:
            continue
        c = row.geometry.centroid
        name = row.get("name")
        name = name if isinstance(name, str) and name.strip() else None
        if kind == "hub" and name and row.get("station") == "subway":
            name = "м. " + name   # "м." = metro; translit.en() turns it into "<name> Metro"
        out.append({"kind": kind, "lon": c.x, "lat": c.y, "name": name, "key": h(idx)})
    return out


def pick_zones(cands, n, min_d):
    """By type quotas, thinned out: no closer than min_d meters to each other. Named points first."""
    picked = []

    def ok(c):
        return all(metres((c["lon"], c["lat"]), (p["lon"], p["lat"])) >= min_d for p in picked)

    order = sorted(cands, key=lambda c: (c["name"] is None, c["key"]))
    for kind, share in QUOTA.items():
        want = max(1, round(n * share)) if n >= len(QUOTA) else 0
        for c in order:
            if sum(p["kind"] == kind for p in picked) >= want or len(picked) >= n:
                break
            if c["kind"] == kind and ok(c):
                picked.append(c)
    for d in (min_d, min_d * .7, min_d * .5, min_d * .3):   # fill up with any type, relaxing the spacing
        for c in order:
            if len(picked) >= n:
                break
            if c not in picked and all(metres((c["lon"], c["lat"]), (p["lon"], p["lat"])) >= d for p in picked):
                picked.append(c)
    return picked[:n]


def districts(place, pts, center):
    """District names (English): OSM boundaries (admin_level 8–10 inside the city), otherwise compass sectors from the center."""
    try:
        b = ox.features_from_polygon(area(place)[1], {"boundary": "administrative"})
        b = b[b.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
        for level in ("9", "8", "10"):
            sub = b[(b.get("admin_level") == level) & b["name"].notna()] if "admin_level" in b else b.iloc[0:0]
            if len(sub) < 2:
                continue
            names = []
            for lon, lat in pts:
                p = Point(lon, lat)
                hit = sub[sub.geometry.contains(p)]
                names.append(en(hit.iloc[0]["name"].replace(" район", "").strip()) if len(hit) else None)
            real = {x for x in names if x} - {None}
            # the city's own boundary ("urban settlement …") is not a district: need at least 2 different districts
            if sum(x is not None for x in names) >= .8 * len(pts) and len(real) >= 2:
                return [x or "Other" for x in names], "OSM"
    except Exception as e:  # noqa: BLE001 — there may be no boundaries, then compass sectors
        print("districts: no OSM boundaries:", type(e).__name__)
    far = max(metres(p, center) for p in pts) or 1
    out = []
    for lon, lat in pts:
        if metres((lon, lat), center) < far * .3:
            out.append("Center")
            continue
        ang = math.degrees(math.atan2((lat - center[1]) * bd.M_LAT, (lon - center[0]) * bd.M_LON)) % 360
        out.append(SECTORS[int((ang + 22.5) // 45) % 8] if len(pts) > 12 else SECTORS[::2][int((ang + 45) // 90) % 4])
    return out, "compass sectors"


def _rings(geom, tol=0.0002):
    """Outer rings of a polygon as [[lon, lat], ...]; ~15 m simplification, holes are not needed for an outline."""
    geom = geom.simplify(tol)
    parts = geom.geoms if isinstance(geom, MultiPolygon) else [geom] if isinstance(geom, Polygon) else []
    return [[[round(x, 5), round(y, 5)] for x, y in g.exterior.coords] for g in parts if g.area > 1e-7]


def district_shapes(place, zones, center, src):
    """District borders for the map outline: {name: [ring, ...]}.
    OSM: administrative boundaries matched by English name (translit.en); compass sectors: wedges clipped to the city boundary."""
    names = sorted({en(z["district"]) for z in zones} - {"Other"})
    out = {}
    if src == "OSM":
        b = ox.features_from_polygon(area(place)[1], {"boundary": "administrative"})
        b = b[b.geometry.geom_type.isin(["Polygon", "MultiPolygon"]) & b["name"].notna()]
        norm = b["name"].str.replace(" район", "", regex=False).str.strip().map(en)
        for d in names:
            for level in ("9", "8", "10"):
                sub = b[(norm == d) & (b.get("admin_level") == level)]
                if len(sub):
                    out[d] = _rings(unary_union(list(sub.geometry)))
                    break
        return out
    city = area(place)[0]
    pts = [tuple(z["pos"]) for z in zones]
    far = max(metres(p, center) for p in pts) or 1
    to_deg = lambda x, y: (center[0] + x / bd.M_LON, center[1] + y / bd.M_LAT)  # noqa: E731 — meters from the center → lon, lat
    r0, big = far * .3, far * 6
    core = Polygon([to_deg(r0 * math.cos(a), r0 * math.sin(a)) for a in (i * math.pi / 48 for i in range(96))])
    n8 = len(pts) > 12
    for d in names:
        if d == "Center":
            geom = core
        else:
            step = 45 if n8 else 90
            mid = (SECTORS.index(d) * 45) % 360
            a0, a1 = math.radians(mid - step / 2), math.radians(mid + step / 2)
            wedge = Polygon([center] + [to_deg(big * math.cos(a0 + (a1 - a0) * k / 16), big * math.sin(a0 + (a1 - a0) * k / 16)) for k in range(17)])
            geom = wedge.difference(core)
        out[d] = _rings(geom.intersection(city))
    return out


def add_shapes(slug):
    """Add district borders to an already built cities/<slug>.json (without rebuilding the city)."""
    path = OUT / f"{slug}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    place = CITIES[slug][1]
    lat0, lon0 = ox.geocode(place)
    shapes = district_shapes(place, data["zones"], (lon0, lat0), data.get("city", {}).get("districts"))
    data["district_shapes"] = shapes
    path.write_text(json.dumps(en_tree(data), ensure_ascii=False), encoding="utf-8")
    print(f"   district borders: {len(shapes)} of {len({z['district'] for z in data['zones']})}, points {sum(len(r) for v in shapes.values() for r in v)}")


def allocate(total, weights):
    """Integer shares of total by weight (largest remainder method)."""
    s = sum(weights)
    raw = [total * w / s for w in weights]
    out = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - out[i], reverse=True)[: total - sum(out)]:
        out[i] += 1
    return out


def build(slug):
    name, place, pop, scooters, n_zones, n_vans, min_d = CITIES[slug]
    print(f"== {name}: road graph")
    D = bd.load_graph(place)
    lat0, lon0 = ox.geocode(place)
    center = (lon0, lat0)
    print(f"   nodes {D.number_of_nodes()}, edges {D.number_of_edges()}; OSM points")
    cands = candidates(place)
    zones_raw = pick_zones(cands, n_zones, min_d)
    # snap to graph nodes, no two zones on one intersection
    used, zones_raw2, nodes = set(), [], []
    for z in zones_raw:
        node = bd.nearest(D, z["lat"], z["lon"])
        if node in used:
            continue
        used.add(node)
        zones_raw2.append(z)
        nodes.append(node)
    pts = [D.nodes[n]["pos"] for n in nodes]
    dist_names, dist_src = districts(place, pts, center)
    rnd = random.Random(h(slug))
    cur = allocate(scooters, [CUR_W[z["kind"]] * math.exp(rnd.gauss(0, .35)) for z in zones_raw2])
    tgt = allocate(round(scooters * .92), [TGT_W[z["kind"]] * math.exp(rnd.gauss(0, .35)) for z in zones_raw2])
    seen_names, zones = {}, []
    for z, c, t, dn, n in zip(zones_raw2, cur, tgt, dist_names, nodes):
        st = next((d["name"] for _, _, d in D.out_edges(n, data=True) if d["name"] != bd.UNNAMED), None)
        nm = z["name"]
        if not nm:
            nm = f"{TYPE_NAME[z['kind']]} · {st}" if st else TYPE_NAME[z["kind"]]
        elif z["kind"] in ("business", "mall") and st:
            nm = f"{nm} · {st}"            # chain stores are told apart by street
        if len(nm) > 42:
            nm = nm[:40].rstrip() + "…"
        seen_names[nm] = seen_names.get(nm, 0) + 1
        if seen_names[nm] > 1:
            nm = f"{nm} ({seen_names[nm]})"
        zones.append((nm, z["kind"], D.nodes[n]["pos"][1], D.nodes[n]["pos"][0], c, t, dn))
    # vans: starts spread over the city (the point farthest from the ones already picked)
    starts = [min(range(len(pts)), key=lambda i: metres(pts[i], center))]
    while len(starts) < min(n_vans, len(pts)):
        starts.append(max(range(len(pts)), key=lambda i: min(metres(pts[i], pts[j]) for j in starts)))
    vans = [(f"V{i + 1}", VAN_COLORS[i % len(VAN_COLORS)], pts[s][1], pts[s][0]) for i, s in enumerate(starts)]
    moved = sum(max(0, t - c) for *_, c, t, _ in zones)
    print(f"   zones {len(zones)}, scooters {sum(z[4] for z in zones)}, to move {moved}, vans {len(vans)}, districts: {dist_src}")
    city = {"slug": slug, "name": name, "population": pop, "districts": dist_src}
    bd.build(D, zones, vans, OUT / f"{slug}.json", (center[1], center[0]), city=city, zone_nodes=nodes)
    add_shapes(slug)
    write_index()


def write_index():
    """cities/index.json: the list of built cities for the page's select.
    The "brief scale" demo (data.json) is not a city; scenarios have their own select."""
    items = []
    for slug, (name, *_rest) in CITIES.items():
        f = OUT / f"{slug}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        items.append({"slug": slug, "name": name, "file": f"cities/{slug}.json",
                      "scooters": d["metrics"]["scooters"], "zones": len(d["zones"]), "vans": len(d["vans"])})
    (OUT / "index.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    args = sys.argv[1:] or ["kazan"]
    # build_city.py shapes <slug|all>: only add district borders to built cities
    job = add_shapes if args[0] == "shapes" else build
    args = args[1:] if args[0] == "shapes" else args
    failed = []
    for slug in (list(CITIES) if args == ["all"] else args):
        try:
            job(slug)
        except Exception as e:  # noqa: BLE001 — one city (network, Overpass) must not stop the rest
            failed.append(slug)
            print(f"!! {slug}: {type(e).__name__}: {str(e)[:200]}")
    if failed:
        print("not built:", ", ".join(failed), "— run them again")
        sys.exit(1)
