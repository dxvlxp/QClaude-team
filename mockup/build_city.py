"""Данные карты для города: парковки из OSM, самокаты, фургоны, план и ДТП -> mockup/cities/<slug>.json.

    .venv/bin/python mockup/build_city.py kazan
    .venv/bin/python mockup/build_city.py all

Масштаб ограничен ради скорости страницы: не больше 500 самокатов на город.
Ориентир по Казани: Whoosh ~4,9 тыс. самокатов, ~1,4 тыс. парковок (2025). Мы показываем
срез ~500 самокатов / 60 парковок; малые города — меньше (допущение, см. docs/PROJECT.md).
Планировщик — тот же моковый жадный план из build_data.py (не решатель бенчмарка).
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

OUT = Path(__file__).resolve().parent / "cities"

# slug: name, OSM place, population (≈, для справки), scooters, zones, vans, min distance between zones (m)
CITIES = {
    "kazan":       ("Казань",      "Казань, Россия",                       1_318_000, 500, 60, 8, 650),
    "yoshkar-ola": ("Йошкар-Ола",  "Йошкар-Ола, Марий Эл, Россия",           281_000, 170, 22, 4, 450),
    "nizhnekamsk": ("Нижнекамск",  "Нижнекамск, Татарстан, Россия",          241_000, 150, 20, 3, 400),
    "almetyevsk":  ("Альметьевск", "Альметьевск, Татарстан, Россия",         159_000, 110, 15, 3, 400),
    "elabuga":     ("Елабуга",     "Елабуга, Татарстан, Россия",              74_000,  70, 10, 2, 350),
    "baltasi":     ("Балтаси",     "Балтаси, Балтасинский район, Татарстан, Россия", 8_000, 30, 5, 2, 200),
}

# точки OSM -> тип зоны (типы те же, что в демо-сценарии)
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
TYPE_RU = {"residential": "Жилой квартал", "hub": "Остановка", "park": "Парк", "business": "Магазин",
           "mall": "ТЦ", "nightlife": "Досуг", "university": "Вуз"}
# ночь перед утром: вечером самокаты остались у досуга, ТЦ и офисов, утром нужны у домов и транспорта
CUR_W = {"nightlife": 1.8, "park": 1.5, "mall": 1.4, "business": 1.3, "university": 1.0, "hub": 1.0, "residential": .6}
TGT_W = {"residential": 1.6, "hub": 1.3, "university": 1.1, "business": .7, "mall": .6, "park": .5, "nightlife": .4}
VAN_COLORS = [[88, 86, 214], [48, 176, 199], [255, 45, 85], [175, 82, 222], [162, 132, 94],
              [0, 128, 128], [199, 90, 150], [100, 110, 130]]
SECTORS = ["Восток", "Северо-Восток", "Север", "Северо-Запад", "Запад", "Юго-Запад", "Юг", "Юго-Восток"]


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
    """Граница города и её упрощённая версия для запросов: у детальной границы Overpass отвечает 413."""
    poly = ox.geocode_to_gdf(place).geometry.iloc[0]
    # упрощаем, расширяем грубым буфером и упрощаем ещё раз — иначе скруглённые углы буфера дают тысячи точек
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
            name = "м. " + name
        out.append({"kind": kind, "lon": c.x, "lat": c.y, "name": name, "key": h(idx)})
    return out


def pick_zones(cands, n, min_d):
    """По квотам типов, с прореживанием: не ближе min_d метров друг к другу. Сначала точки с названием."""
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
    for d in (min_d, min_d * .7, min_d * .5, min_d * .3):   # добираем любым типом, ослабляя прореживание
        for c in order:
            if len(picked) >= n:
                break
            if c not in picked and all(metres((c["lon"], c["lat"]), (p["lon"], p["lat"])) >= d for p in picked):
                picked.append(c)
    return picked[:n]


def districts(place, pts, center):
    """Названия районов: границы OSM (admin_level 8–10 внутри города), иначе стороны света от центра."""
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
                names.append(hit.iloc[0]["name"].replace(" район", "").strip() if len(hit) else None)
            real = {x for x in names if x} - {None}
            # граница самого города («городское поселение …») — не районы: нужны хотя бы 2 разных района
            if sum(x is not None for x in names) >= .8 * len(pts) and len(real) >= 2:
                return [x or "Другие" for x in names], "OSM"
    except Exception as e:  # noqa: BLE001 — границ может не быть, тогда стороны света
        print("districts: границы OSM не найдены:", type(e).__name__)
    far = max(metres(p, center) for p in pts) or 1
    out = []
    for lon, lat in pts:
        if metres((lon, lat), center) < far * .3:
            out.append("Центр")
            continue
        ang = math.degrees(math.atan2((lat - center[1]) * bd.M_LAT, (lon - center[0]) * bd.M_LON)) % 360
        out.append(SECTORS[int((ang + 22.5) // 45) % 8] if len(pts) > 12 else SECTORS[::2][int((ang + 45) // 90) % 4])
    return out, "стороны света"


def _rings(geom, tol=0.0002):
    """Внешние контуры полигона в [[lon, lat], ...]; упрощение ~15 м, дырки не нужны для обводки."""
    geom = geom.simplify(tol)
    parts = geom.geoms if isinstance(geom, MultiPolygon) else [geom] if isinstance(geom, Polygon) else []
    return [[[round(x, 5), round(y, 5)] for x, y in g.exterior.coords] for g in parts if g.area > 1e-7]


def district_shapes(place, zones, center, src):
    """Границы районов для обводки на карте: {название: [контур, ...]}.
    OSM — административные границы с теми же названиями, что у зон; стороны света — сектора, обрезанные по границе города."""
    names = sorted({z["district"] for z in zones} - {"Другие"})
    out = {}
    if src == "OSM":
        b = ox.features_from_polygon(area(place)[1], {"boundary": "administrative"})
        b = b[b.geometry.geom_type.isin(["Polygon", "MultiPolygon"]) & b["name"].notna()]
        norm = b["name"].str.replace(" район", "", regex=False).str.strip()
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
    to_deg = lambda x, y: (center[0] + x / bd.M_LON, center[1] + y / bd.M_LAT)  # noqa: E731 — метры от центра → lon, lat
    r0, big = far * .3, far * 6
    core = Polygon([to_deg(r0 * math.cos(a), r0 * math.sin(a)) for a in (i * math.pi / 48 for i in range(96))])
    n8 = len(pts) > 12
    for d in names:
        if d == "Центр":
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
    """Дописать границы районов в уже собранный cities/<slug>.json (без пересборки города)."""
    path = OUT / f"{slug}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    place = CITIES[slug][1]
    lat0, lon0 = ox.geocode(place)
    shapes = district_shapes(place, data["zones"], (lon0, lat0), data.get("city", {}).get("districts"))
    data["district_shapes"] = shapes
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"   границы районов: {len(shapes)} из {len({z['district'] for z in data['zones']})}, точек {sum(len(r) for v in shapes.values() for r in v)}")


def allocate(total, weights):
    """Целые доли total по весам (метод наибольших остатков)."""
    s = sum(weights)
    raw = [total * w / s for w in weights]
    out = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - out[i], reverse=True)[: total - sum(out)]:
        out[i] += 1
    return out


def build(slug):
    name, place, pop, scooters, n_zones, n_vans, min_d = CITIES[slug]
    print(f"== {name}: граф дорог")
    D = bd.load_graph(place)
    lat0, lon0 = ox.geocode(place)
    center = (lon0, lat0)
    print(f"   узлов {D.number_of_nodes()}, рёбер {D.number_of_edges()}; точки OSM")
    cands = candidates(place)
    zones_raw = pick_zones(cands, n_zones, min_d)
    # привязка к узлам графа, без двух зон на одном перекрёстке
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
        st = next((d["name"] for _, _, d in D.out_edges(n, data=True) if d["name"] != "безымянная улица"), None)
        nm = z["name"]
        if not nm:
            nm = f"{TYPE_RU[z['kind']]} · {st}" if st else TYPE_RU[z["kind"]]
        elif z["kind"] in ("business", "mall") and st:
            nm = f"{nm} · {st}"            # сетевые магазины различаем по улице
        if len(nm) > 42:
            nm = nm[:40].rstrip() + "…"
        seen_names[nm] = seen_names.get(nm, 0) + 1
        if seen_names[nm] > 1:
            nm = f"{nm} ({seen_names[nm]})"
        zones.append((nm, z["kind"], D.nodes[n]["pos"][1], D.nodes[n]["pos"][0], c, t, dn))
    # фургоны: старты разнесены по городу (самая дальняя точка от уже выбранных)
    starts = [min(range(len(pts)), key=lambda i: metres(pts[i], center))]
    while len(starts) < min(n_vans, len(pts)):
        starts.append(max(range(len(pts)), key=lambda i: min(metres(pts[i], pts[j]) for j in starts)))
    vans = [(f"V{i + 1}", VAN_COLORS[i % len(VAN_COLORS)], pts[s][1], pts[s][0]) for i, s in enumerate(starts)]
    moved = sum(max(0, t - c) for *_, c, t, _ in zones)
    print(f"   зон {len(zones)}, самокатов {sum(z[4] for z in zones)}, нужно перевезти {moved}, фургонов {len(vans)}, районы: {dist_src}")
    city = {"slug": slug, "name": name, "population": pop, "districts": dist_src}
    bd.build(D, zones, vans, OUT / f"{slug}.json", (center[1], center[0]), city=city, zone_nodes=nodes)
    add_shapes(slug)
    write_index()


def write_index():
    """cities/index.json — список собранных городов для селекта на странице.
    Демо-сценарий «масштаб ТЗ» (data.json) в список городов не входит — сценарии будут отдельным селектом."""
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
    # build_city.py shapes <slug|all> — только дописать границы районов в собранные города
    job = add_shapes if args[0] == "shapes" else build
    args = args[1:] if args[0] == "shapes" else args
    failed = []
    for slug in (list(CITIES) if args == ["all"] else args):
        try:
            job(slug)
        except Exception as e:  # noqa: BLE001 — один город (сеть, Overpass) не должен останавливать остальные
            failed.append(slug)
            print(f"!! {slug}: {type(e).__name__}: {str(e)[:200]}")
    if failed:
        print("не собраны:", ", ".join(failed), "— запустите для них ещё раз")
        sys.exit(1)
