"""Почасовая погода по сетке точек над Казанью -> mockup/weather.json.

Источник — Open-Meteo: бесплатно, без ключа, все точки одним запросом.

Из сетки на странице получаются зоны дождя и снега, они меняются по часам.
Запуск: .venv/bin/python mockup/weather.py   (нужен только certifi — он ставится вместе с osmnx)
Для города из cities/: .venv/bin/python mockup/weather.py yoshkar-ola   (или all) -> cities/<город>.weather.json,
рамка — по зонам и фургонам города с запасом ~3 км.
"""
import sys
import json
import ssl
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).with_name("weather.json")
# рамка графа дорог Казани с небольшим запасом
LON0, LON1, LAT0, LAT1 = 48.80, 49.37, 55.65, 55.93
NX, NY = 7, 5          # 35 точек: шаг ~ 6 км по долготе, 7 км по широте
HOURS = 48             # прогноз на двое суток вперёд

KIND = {"none": 0, "rain": 1, "snow": 2, "mix": 3}


def city_box(slug):
    """Рамка города по зонам и маршрутам фургонов из cities/<slug>.json, с запасом ~3 км."""
    d = json.loads((OUT.parent / "cities" / f"{slug}.json").read_text(encoding="utf-8"))
    pts = [z["pos"] for z in d["zones"]] + [p[:2] for v in d["vans"] for p in v["trip"]]
    lons, lats = [p[0] for p in pts], [p[1] for p in pts]
    dlon, dlat = 0.05, 0.027
    return min(lons) - dlon, max(lons) + dlon, min(lats) - dlat, max(lats) + dlat


def grid():
    pts = []
    for j in range(NY):
        for i in range(NX):
            pts.append((round(LAT0 + (LAT1 - LAT0) * j / (NY - 1), 4),
                        round(LON0 + (LON1 - LON0) * i / (NX - 1), 4)))
    return pts


try:  # python.org-сборка на macOS не видит системные сертификаты
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "qclaude-mockup", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        return json.load(r)


# ---------- Open-Meteo ----------
def wmo_kind(code, rain, snow):
    if snow > 0 and rain > 0:
        return "mix"
    if snow > 0 or code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if rain > 0 or 51 <= code <= 67 or 80 <= code <= 82 or code >= 95:
        return "rain"
    return "none"


def from_open_meteo(pts):
    q = urllib.parse.urlencode({
        "latitude": ",".join(str(p[0]) for p in pts),
        "longitude": ",".join(str(p[1]) for p in pts),
        "hourly": "precipitation,rain,snowfall,weather_code,temperature_2m,wind_speed_10m",
        "wind_speed_unit": "ms", "timezone": "Europe/Moscow", "forecast_days": 3,
    })
    res = http("https://api.open-meteo.com/v1/forecast?" + q)
    res = res if isinstance(res, list) else [res]
    times = res[0]["hourly"]["time"]
    now = datetime.now().replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:00")
    start = max(0, times.index(now)) if now in times else 0
    idx = range(start, min(start + HOURS, len(times)))
    hours = []
    for k in idx:
        row = []
        for r in res:
            h = r["hourly"]
            kind = wmo_kind(h["weather_code"][k], h["rain"][k] or 0, h["snowfall"][k] or 0)
            row.append([KIND[kind], round(h["precipitation"][k] or 0, 2),
                        round(h["temperature_2m"][k], 1), round(h["wind_speed_10m"][k], 1)])
        hours.append(row)
    return "Open-Meteo", [times[k] for k in idx], hours


def main(out_path=None):
    pts = grid()
    source, times, hours = from_open_meteo(pts)
    OUT_ = out_path or OUT
    out = {"source": source, "fetched": datetime.now().strftime("%Y-%m-%d %H:%M"),
           "nx": NX, "ny": NY, "bbox": [LON0, LAT0, LON1, LAT1],
           "fields": ["kind(0 нет,1 дождь,2 снег,3 мокрый снег)", "осадки мм/ч", "t °C", "ветер м/с"],
           "times": times, "hours": hours}
    OUT_.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    wet = sum(1 for row in hours for c in row if c[0])
    print(f"{source}: {len(pts)} точек × {len(times)} ч, {times[0]} … {times[-1]}, "
          f"ячеек с осадками {wet}/{len(pts) * len(times)} -> {OUT_.name} ({OUT_.stat().st_size // 1024} КБ)")


def for_city(slug):
    """Сетка 7×5 для больших рамок, 4×3 для маленьких городов."""
    global LON0, LON1, LAT0, LAT1, NX, NY
    LON0, LON1, LAT0, LAT1 = (round(x, 4) for x in city_box(slug))
    big = (LON1 - LON0) * 63 > 25            # шире ~25 км
    NX, NY = (7, 5) if big else (4, 3)
    main(OUT.parent / "cities" / f"{slug}.weather.json")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        main()
    else:
        idx = json.loads((OUT.parent / "cities" / "index.json").read_text(encoding="utf-8"))
        slugs = [c["slug"] for c in idx if c["file"].startswith("cities/")] if args == ["all"] else args
        for slug in slugs:
            for_city(slug)
