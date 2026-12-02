"""Mockup: loads central Kazan from OSM, builds a mock rebalancing plan
and writes mockup/data.json for the deck.gl page.

Everything here is simplified (networkx Dijkstra + a greedy plan), only to show
what the prototype will look like. The real A* and SA live in planner/.
"""
import json
import math
from pathlib import Path

import networkx as nx
import osmnx as ox

try:  # run as a script from mockup/ or imported as mockup.build_data (planner/demo.py)
    from translit import en_tree
except ImportError:
    from mockup.translit import en_tree

OUT = Path(__file__).parent
ox.settings.cache_folder = str(OUT / ".cache")
ox.settings.use_cache = True

PLACE = "Казань, Россия"   # OSM geocoder query and cache key (kept in Russian)
CENTER = (55.7960, 49.1400)
CAP = 10
UNNAMED = "Unnamed Street"
SERVICE = 90  # seconds per pickup / drop-off at a zone

# name, type, lat, lon, current, target  (approximate coordinates, the nearest node is used)
ZONES = [
    # center
    ("Baumana Street", "nightlife", 55.7900, 49.1150, 22, 7),
    ("Kabana Embankment", "park", 55.7795, 49.1235, 14, 6),
    ("Black Lake", "park", 55.7944, 49.1176, 10, 5),
    ("Kremlyovskaya Embankment", "park", 55.8005, 49.1030, 12, 5),
    ("Tukaya Square Metro", "hub", 55.7876, 49.1224, 9, 7),
    ("Railway Station", "hub", 55.7880, 49.0996, 8, 10),
    ("Kazan Federal University", "university", 55.7905, 49.1215, 6, 9),
    ("Suvar Plaza", "business", 55.7838, 49.1370, 10, 4),
    ("Staro-Tatarskaya Sloboda", "residential", 55.7810, 49.1120, 3, 9),
    ("Sukonnaya Sloboda", "residential", 55.7770, 49.1430, 2, 8),
    # Novo-Savinovsky and Moskovsky
    ("Kazan Arena", "nightlife", 55.8205, 49.1610, 12, 4),
    ("Yamasheva Avenue", "residential", 55.8270, 49.1200, 3, 11),
    ("Kozya Sloboda Metro", "hub", 55.8170, 49.0980, 5, 8),
    ("Yashlek Metro", "residential", 55.8270, 49.0830, 2, 8),
    ("Severny Station Metro", "hub", 55.8410, 49.0820, 4, 6),
    # Privolzhsky and Sovetsky
    ("Universiade Village", "university", 55.7420, 49.1830, 11, 6),
    ("Gorki Metro", "residential", 55.7610, 49.1900, 3, 9),
    ("Pobedy Avenue Metro", "hub", 55.7500, 49.2100, 5, 7),
    ("Azino", "residential", 55.7560, 49.2150, 2, 9),
    ("Mega / Koltso", "mall", 55.7660, 49.2180, 12, 4),
]  # ~150 scooters in total (brief: 150–200); vans start empty

VANS = [
    ("V1", [88, 86, 214], 55.7985, 49.1110),
    ("V2", [48, 176, 199], 55.7860, 49.1290),
    ("V3", [255, 45, 85], 55.8250, 49.1050),
    ("V4", [175, 82, 222], 55.7550, 49.1950),
    ("V5", [162, 132, 94], 55.8100, 49.1400),
]


# Traffic: time = base (OSM maxspeed / speed by road class) × factor(slot, class) × per-segment spread.
SLOTS = ["morning", "day", "evening", "night"]
TRAFFIC = {  # road class -> factors per slot
    "major":  {"morning": 1.9, "day": 1.4, "evening": 2.1, "night": 1.05},
    "medium": {"morning": 1.5, "day": 1.25, "evening": 1.6, "night": 1.0},
    "minor":  {"morning": 1.15, "day": 1.1, "evening": 1.2, "night": 1.0},
}
CLASS_OF = {"motorway": "major", "trunk": "major", "primary": "major",
            "secondary": "medium", "tertiary": "medium"}


def road_class(hw):
    if isinstance(hw, list):
        hw = hw[0]
    return CLASS_OF.get((hw or "").replace("_link", ""), "minor")


def jam_of(u, v, cls):
    """Traffic factors of a segment per slot: base by class × deterministic ±25% spread."""
    h = ((min(u, v) * 2654435761) ^ (max(u, v) * 40503)) % 1000 / 1000.0
    k = 0.75 + 0.5 * h
    return [round(1 + (TRAFFIC[cls][sl] - 1) * k * (1.6 if sl != "night" and h > 0.85 else 1), 2) for sl in SLOTS]


PLAN_SLOT = SLOTS.index("night")
MAX_DETOUR = 600  # s: the demo accident is chosen with a noticeable but plausible detour


def load_graph(place=None):
    G = ox.graph_from_place(place or PLACE, network_type="drive")
    G = ox.truncate.largest_component(G, strongly=True)
    G = ox.add_edge_speeds(G)
    G = ox.add_edge_travel_times(G)
    D = nx.DiGraph()
    for u, v, _, d in G.edges(keys=True, data=True):
        cls = road_class(d.get("highway"))
        jam = jam_of(u, v, cls)
        tt = float(d["travel_time"]) * jam[PLAN_SLOT]
        if D.has_edge(u, v) and D[u][v]["tt"] <= tt:
            continue
        pu = (G.nodes[u]["x"], G.nodes[u]["y"])
        if "geometry" in d:
            pts = [list(c) for c in d["geometry"].coords]
            if dist2(pts[0], pu) > dist2(pts[-1], pu):
                pts.reverse()
        else:
            pts = [list(pu), [G.nodes[v]["x"], G.nodes[v]["y"]]]
        name = d.get("name")
        if isinstance(name, list):
            name = name[0]
        D.add_edge(u, v, tt=tt, length=float(d["length"]), coords=pts, name=name or UNNAMED,
                   cls=cls, jam=jam)
    for n in D.nodes:
        D.nodes[n]["pos"] = (G.nodes[n]["x"], G.nodes[n]["y"])
    return D


def dist2(a, b):
    kx = math.cos(math.radians(55.79))
    return ((a[0] - b[0]) * kx) ** 2 + (a[1] - b[1]) ** 2


def nearest(D, lat, lon):
    return min(D.nodes, key=lambda n: dist2(D.nodes[n]["pos"], (lon, lat)))


def seg_len(a, b):
    return math.sqrt(dist2(a, b))


class Router:
    def __init__(self, D):
        self.D = D
        self.blocked = None  # (u, v), closed in both directions
        self.cache = {}

    def graph(self):
        if not self.blocked:
            return self.D
        u, v = self.blocked
        return nx.restricted_view(self.D, [], [(u, v), (v, u)])

    def sssp(self, src):
        """(distances, predecessors) from src; storing predecessors instead of whole paths saves memory."""
        key = (src, self.blocked)
        if key not in self.cache:
            pred, dist = nx.dijkstra_predecessor_and_distance(self.graph(), src, weight="tt")
            self.cache[key] = (dist, pred)
        return self.cache[key]

    def path(self, src, dst):
        dist, pred = self.sssp(src)
        p = [dst]
        while p[-1] != src:
            p.append(pred[p[-1]][0])
        return dist[dst], p[::-1]


def path_times(D, path, t0):
    """Arrival times at every node of a path."""
    ts = [t0]
    for a, b in zip(path, path[1:]):
        ts.append(ts[-1] + D[a][b]["tt"])
    return ts


def path_len(D, path):
    """Path length in meters, for the "total distance" metric."""
    return sum(D[a][b]["length"] for a, b in zip(path, path[1:]))


def plan(D, zone_nodes, block=None, zones=None, vans_cfg=None):
    """Greedy plan. block = {"t": ..., "edge": (u, v)} is a closure while driving.
    zones — [(name, type, lat, lon, current, target, ...)], vans_cfg — [(id, color, lat, lon)];
    the default is the ZONES / VANS demo."""
    zones = zones or ZONES
    router = Router(D)
    surplus = {i: z[4] - z[5] for i, z in enumerate(zones) if z[4] > z[5]}
    deficit = {i: z[5] - z[4] for i, z in enumerate(zones) if z[5] > z[4]}
    vans = [
        {"id": v[0], "node": nearest(D, v[2], v[3]), "t": 0.0, "load": 0, "legs": [], "done": False}
        for v in (vans_cfg or VANS)
    ]
    replan = None

    def drive(van, dst):
        nonlocal replan
        blocked_now = bool(block) and van["t"] >= block["t"]
        router.blocked = block["edge"] if blocked_now else None
        _, p = router.path(van["node"], dst)
        ts = path_times(D, p, van["t"])
        if block and not blocked_now and replan is None and ts[-1] > block["t"]:
            # the trip is under way at the closure: if the closed edge is ahead, reroute
            u, v = block["edge"]
            edges = list(zip(p, p[1:]))
            hit = next((k for k, e in enumerate(edges) if e in ((u, v), (v, u))), None)
            if hit is not None and ts[hit] > block["t"]:
                cut = max(k for k in range(hit + 1) if ts[k] <= block["t"])
                router.blocked = block["edge"]
                while dst not in router.sssp(p[cut])[0] and cut > 0:
                    cut -= 1  # no detour from this point, turn back earlier
                if dst not in router.sssp(p[cut])[0]:
                    router.blocked = None
                    return p, ts
                _, tail = router.path(p[cut], dst)
                replan = {"van": van["id"], "t": block["t"], "edge": (u, v),
                          "ghost": coords_of(D, p[cut:]), "old_eta": ts[-1], "old_len": path_len(D, p)}
                p = p[: cut + 1] + tail[1:]
                ts = path_times(D, p, van["t"])
                replan["new_eta"] = ts[-1]
                replan["new_len"] = path_len(D, p)
        return p, ts

    while sum(deficit.values()) > 0:
        active = [v for v in vans if not v["done"]]
        if not active:
            break
        van = min(active, key=lambda v: v["t"])
        router.blocked = block["edge"] if block and van["t"] >= block["t"] else None
        in_vans = sum(v["load"] for v in vans)
        need = sum(deficit.values()) - in_vans
        if van["load"] == 0 or (van["load"] < CAP and need > 0 and not deficit_reachable_cheaper(router, van, surplus, deficit, zone_nodes)):
            cands = [i for i, s in surplus.items() if s > 0]
            if need <= 0 or not cands:
                if van["load"] == 0:
                    van["done"] = True
                    continue
                cands = []
            if cands:
                dist, _ = router.sssp(van["node"])
                z = min(cands, key=lambda i: dist[zone_nodes[i]])
                q = min(surplus[z], CAP - van["load"], need)
                action = "pickup"
                surplus[z] -= q
                van["load"] += q
            else:
                z, q, action = drop_target(router, van, deficit, zone_nodes)
        else:
            z, q, action = drop_target(router, van, deficit, zone_nodes)
        p, ts = drive(van, zone_nodes[z])
        t_arr = ts[-1]
        van["legs"].append(
            {"path": p, "ts": ts, "zone": z, "action": action, "qty": q, "dist": path_len(D, p),
             "t_arr": t_arr, "t_dep": t_arr + SERVICE, "load_after": van["load"]}
        )
        van["node"] = zone_nodes[z]
        van["t"] = t_arr + SERVICE
    return vans, replan


def deficit_reachable_cheaper(router, van, surplus, deficit, zone_nodes):
    """If there is load and a deficit is closer than a surplus, deliver."""
    dist, _ = router.sssp(van["node"])
    ds = [dist[zone_nodes[i]] for i, s in surplus.items() if s > 0]
    dd = [dist[zone_nodes[i]] for i, d in deficit.items() if d > 0]
    if not dd:
        return False
    return not ds or min(dd) <= min(ds)


def drop_target(router, van, deficit, zone_nodes):
    dist, _ = router.sssp(van["node"])
    cands = [i for i, d in deficit.items() if d > 0]
    z = min(cands, key=lambda i: dist[zone_nodes[i]])
    q = min(deficit[z], van["load"])
    deficit[z] -= q
    van["load"] -= q
    return z, q, "drop"


def coords_of(D, path):
    pts = []
    for a, b in zip(path, path[1:]):
        c = D[a][b]["coords"]
        pts.extend(c if not pts else c[1:])
    return pts


def trip_of(D, van):
    """[[lon, lat, t, m], ...]: time is spread evenly along the edge length,
    m is the van distance in meters up to this point."""
    trip, m = [], 0.0
    for leg in van["legs"]:
        for (a, b), ta in zip(zip(leg["path"], leg["path"][1:]), leg["ts"]):
            c = D[a][b]["coords"]
            lens = [seg_len(p, q) for p, q in zip(c, c[1:])]
            total = sum(lens) or 1.0
            t = ta
            if not trip:
                trip.append([c[0][0], c[0][1], round(t, 1), 0.0])
            for q, L in zip(c[1:], lens):
                t += D[a][b]["tt"] * L / total
                m += D[a][b]["length"] * L / total
                trip.append([q[0], q[1], round(t, 1), round(m, 1)])
        last = trip[-1] if trip else None
        if last:
            trip.append([last[0], last[1], round(leg["t_dep"], 1), round(m, 1)])
    return trip

M_LAT = 110_540.0
M_LON = 111_320.0 * math.cos(math.radians(55.79))


def scooter_slots(streets, center, n, radius=150.0, step=7.0, spacing=9.0, offset=5.0):
    for r in (radius, radius + 50, radius + 100, radius + 150):
        pts = _slots(streets, center, n, r, step, spacing, offset)
        if len(pts) >= n:
            return pts
    return pts


def _slots(streets, center, n, radius, step, spacing, offset):
    """Spots for n scooters: points along sidewalks (offset from the street axis) around the zone,
    no closer than spacing meters to each other, so each scooter stands apart."""
    cx, cy = center
    to_m = lambda p: ((p[0] - cx) * M_LON, (p[1] - cy) * M_LAT)
    cands = []
    for st in streets:
        pts = [to_m(q) for q in st["path"]]
        if min(math.hypot(x, y) for x, y in pts) > radius + 400:
            continue
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 1e-6:
                continue
            nx_, ny_ = -(y2 - y1) / L, (x2 - x1) / L  # street normal
            for i in range(int(L // step) + 1):
                k = i * step / L
                bx, by = x1 + (x2 - x1) * k, y1 + (y2 - y1) * k
                for side in (1, -1):
                    x, y = bx + side * offset * nx_, by + side * offset * ny_
                    r = math.hypot(x, y)
                    if r <= radius:
                        cands.append((r, x, y))
    cands.sort()
    picked = []
    for r, x, y in cands:
        if all((x - a) ** 2 + (y - b) ** 2 >= spacing ** 2 for a, b in picked):
            picked.append((x, y))
            if len(picked) == n:
                break
    return [[round(cx + x / M_LON, 7), round(cy + y / M_LAT, 7)] for x, y in picked]


def zone_peaks(vans, zones=None):
    """Peak number of scooters at each zone over the whole night."""
    zones = zones or ZONES
    ev = sorted((l for v in vans for l in v["legs"]), key=lambda l: l["t_arr"])
    cnt = [z[4] for z in zones]
    peak = [max(z[4], z[5]) for z in zones]
    for l in ev:
        cnt[l["zone"]] += -l["qty"] if l["action"] == "pickup" else l["qty"]
        peak[l["zone"]] = max(peak[l["zone"]], cnt[l["zone"]])
    return peak


def main():
    build(load_graph(), ZONES, VANS, OUT / "data.json", CENTER)


def build(D, zones, vans_cfg, out_path, center, city=None, zone_nodes=None):
    """Plan with an accident during a trip -> the page data file. city is {"slug", "name", ...} for the city select."""
    zone_nodes = zone_nodes or [nearest(D, z[2], z[3]) for z in zones]

    base, _ = plan(D, zone_nodes, zones=zones, vans_cfg=vans_cfg)
    # For the mockup, close an edge on the longest leg of the van with the longest plan,
    # where the detour is most visible
    v1 = max(base, key=lambda v: max((len(l["path"]) for l in v["legs"]), default=0))
    leg = max(v1["legs"], key=lambda l: len(l["path"]))
    p, ts = leg["path"], leg["ts"]
    best = None
    for k in range(1, len(p) - 1):
        if D[p[k]][p[k + 1]]["name"] == UNNAMED:
            continue
        H = nx.restricted_view(D, [], [(p[k], p[k + 1]), (p[k + 1], p[k])])
        try:
            alt = nx.dijkstra_path_length(H, p[k - 1], p[-1], weight="tt")
        except nx.NetworkXNoPath:
            continue
        detour = alt - (ts[-1] - ts[k - 1])
        if detour > MAX_DETOUR:  # a detour across half the city is unrealistic for a demo
            continue
        if best is None or detour > best[0]:
            best = (detour, k)
    if best is None:  # nothing to close (short legs): plan without an accident
        vans, replan = base, None
    else:
        k = best[1]
        edge = (p[k], p[k + 1])
        t_block = (ts[k - 1] + ts[k]) / 2 if k > 1 else (ts[0] + ts[1]) / 2
        vans, replan = plan(D, zone_nodes, block={"t": t_block, "edge": edge}, zones=zones, vans_cfg=vans_cfg)

    streets, seen = [], set()
    for a, b, d in D.edges(data=True):
        key = frozenset((a, b))
        if key in seen:
            continue
        seen.add(key)
        streets.append({"path": [[round(x, 6), round(y, 6)] for x, y in d["coords"]], "name": d["name"],
                        "cls": d["cls"], "jam": d["jam"]})

    out_vans = []
    for (vid, color, *_), v in zip(vans_cfg, vans):
        out_vans.append({
            "id": vid,
            "color": color,
            "cap": CAP,
            # a van without tasks stays at its start: a one-point route, otherwise the page has nothing to draw
            "trip": trip_of(D, v) or [[round(D.nodes[v["node"]]["pos"][0], 7), round(D.nodes[v["node"]]["pos"][1], 7), 0.0, 0.0]],
            "legs": [
                {"zone": l["zone"], "action": l["action"], "qty": l["qty"],
                 "t0": round(l["ts"][0], 1), "t_arr": round(l["t_arr"], 1),
                 "t_dep": round(l["t_dep"], 1), "load_after": l["load_after"]}
                for l in v["legs"]
            ],
            "end": round(v["legs"][-1]["t_dep"], 1) if v["legs"] else 0,
            "km": round(sum(l["dist"] for l in v["legs"]) / 1000, 2),
        })

    base_end = max(v["legs"][-1]["t_dep"] for v in base if v["legs"])
    data = {
        "center": [center[1], center[0]],
        "start_clock": 23 * 3600,
        "slots": SLOTS, "plan_slot": SLOTS[PLAN_SLOT], "traffic": TRAFFIC,
        "streets": streets,
        "zones": [
            {"name": z[0], "type": z[1], "pos": list(D.nodes[n]["pos"]), "current": z[4], "target": z[5],
             "slots": scooter_slots(streets, D.nodes[n]["pos"], pk),
             **({"district": z[6]} if len(z) > 6 else {})}
            for z, n, pk in zip(zones, zone_nodes, zone_peaks(vans, zones))
        ],
        "nodes": [[round(D.nodes[n]["pos"][0], 7), round(D.nodes[n]["pos"][1], 7)] for n in D.nodes],
        "vans": out_vans,
        "block": None,
        "metrics": {
            "makespan": max(v["end"] for v in out_vans),
            "distance_km": round(sum(v["km"] for v in out_vans), 2),
            "scooters": sum(z[4] for z in zones),
            "makespan_no_block": round(base_end, 1),
            "moved": sum(l["qty"] for v in out_vans for l in v["legs"] if l["action"] == "pickup"),
        },
    }
    if replan:
        u, w = replan["edge"]
        data["block"] = {
            "t": round(replan["t"], 1),
            "van": replan["van"],
            "street": D[u][w]["name"],
            "coords": D[u][w]["coords"],
            "ghost": replan["ghost"],
            "delay": round(replan["new_eta"] - replan["old_eta"], 1),
            "extra_m": round(replan["new_len"] - replan["old_len"]),
        }
    if city:
        data["city"] = city
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(en_tree(data), ensure_ascii=False))   # OSM names -> English
    print(f"nodes={D.number_of_nodes()} edges={D.number_of_edges()} streets={len(streets)}")
    print("metrics", data["metrics"])
    print("slots", [(z["name"], len(z["slots"])) for z in data["zones"]])
    print("block", {k: v for k, v in (data["block"] or {}).items() if k not in ("coords", "ghost")})
    for v in out_vans:
        print(v["id"], [(zones[l["zone"]][0], l["action"], l["qty"]) for l in v["legs"]][:8])
    return data


if __name__ == "__main__":
    main()
