"""English names for map data: Russian / Tatar OSM names -> English.

en("улица Кирова") -> "Kirova Street", en("м. Козья слобода") -> "Kozya Sloboda Metro".
Rules, in order:
  1. EXACT: known whole names (cities, Kazan districts, compass sectors, zone types).
  2. A street type word (улица, проспект, …) is removed and its English word goes to the end.
  3. Common words (школа, парк, ЖК, вокзал, …) are translated in place.
  4. Everything left is transliterated (BGN/PCGN-style, Tatar letters included).
Latin text passes through unchanged, so en() is idempotent and safe to run on built files.

CLI: python3 mockup/translit.py apply   — rewrites mockup/data.json, cities/*.json and cities/scenarios/*.json.
"""

from functools import lru_cache
import json
from pathlib import Path
import re
import sys

CYR = re.compile(r"[А-Яа-яЁёӘәӨөҮүҖҗҢңҺһ]")

EXACT = {
    # cities
    "Казань": "Kazan", "Йошкар-Ола": "Yoshkar-Ola", "Нижнекамск": "Nizhnekamsk", "Альметьевск": "Almetyevsk",
    "Елабуга": "Yelabuga", "Балтаси": "Baltasi",
    # Kazan districts
    "Авиастроительный": "Aviastroitelny", "Вахитовский": "Vakhitovsky", "Кировский": "Kirovsky",
    "Московский": "Moskovsky", "Ново-Савиновский": "Novo-Savinovsky", "Приволжский": "Privolzhsky", "Советский": "Sovetsky",
    # compass sectors and fallbacks (build_city.py)
    "Север": "North", "Юг": "South", "Восток": "East", "Запад": "West", "Северо-Восток": "Northeast",
    "Северо-Запад": "Northwest", "Юго-Восток": "Southeast", "Юго-Запад": "Southwest", "Центр": "Center",
    "Пром Зона": "Industrial Zone", "Промзона": "Industrial Zone", "Другие": "Other", "стороны света": "compass sectors",
    # zone groups and types
    "Жилые": "Residential", "Деловые": "Business", "Транспорт": "Transit", "Отдых": "Leisure", "Станции": "Stations",
    "Жилой квартал": "Residential Block", "Остановка": "Stop", "Парк": "Park", "Магазин": "Store", "ТЦ": "Mall",
    "Досуг": "Leisure", "Вуз": "University",
    # well-known places with a settled English name
    "КФУ": "Kazan Federal University", "Казань Арена": "Kazan Arena", "Ж/д вокзал": "Railway Station",
    "Мега / Кольцо": "Mega / Koltso", "Деревня Универсиады": "Universiade Village", "Чёрное озеро": "Black Lake",
    "безымянная улица": "Unnamed Street",
    # scenario titles
    "Концерт Мунира": "Munir Concert",
    # weather.json field descriptions
    "kind(0 нет,1 дождь,2 снег,3 мокрый снег)": "kind(0 none,1 rain,2 snow,3 sleet)",
    "осадки мм/ч": "precip mm/h", "ветер м/с": "wind m/s",
}

# street types: removed from their place and appended in English
STREET = [
    (r"улица|ул\.", "Street"), (r"проспект|пр-т|пр\.", "Avenue"), (r"переулок|пер\.", "Lane"),
    (r"бульвар|б-р", "Boulevard"), (r"шоссе", "Highway"), (r"площадь|пл\.", "Square"),
    (r"набережная|наб\.", "Embankment"), (r"проезд", "Passage"), (r"тупик", "Dead End"), (r"дамба", "Dam"),
    (r"тракт", "Tract"), (r"мост", "Bridge"), (r"аллея", "Alley"), (r"спуск", "Descent"),
    (r"микрорайон|мкр\.?", "Microdistrict"), (r"дорога", "Road"), (r"линия", "Line"), (r"кольцо", "Ring"),
]
STREET_RE = [(re.compile(rf"(?<![\w-])(?:{p})(?![\w-])", re.I), w) for p, w in STREET]
METRO_RE = re.compile(r"^м\.\s*")

# common words translated in place; longest first
WORDS = sorted({
    "школа-интернат": "Boarding School", "детский сад": "Kindergarten", "жилой комплекс": "Residential Complex",
    "торгово-развлекательный центр": "Mall", "торговый центр": "Mall", "бизнес-центр": "Business Center",
    "спортивный комплекс": "Sports Complex", "ж/д вокзал": "Railway Station", "железнодорожный вокзал": "Railway Station",
    "общеобразовательная": "General Education", "средняя": "Secondary", "основная": "Basic",
    "школа": "School", "гимназия": "Gymnasium", "лицей": "Lyceum", "колледж": "College", "техникум": "Technical School",
    "университет": "University", "институт": "Institute", "академия": "Academy",
    "парк": "Park", "сквер": "Garden", "сад": "Garden", "лес": "Forest", "роща": "Grove",
    "жк": "Residential Complex", "трц": "Mall", "тц": "Mall", "бц": "Business Center",
    "автовокзал": "Bus Station", "вокзал": "Station", "станция": "Station", "остановка": "Stop", "метро": "Metro",
    "больница": "Hospital", "поликлиника": "Clinic", "аптека": "Pharmacy", "рынок": "Market", "стадион": "Stadium",
    "озеро": "Lake", "река": "River", "пруд": "Pond", "деревня": "Village", "посёлок": "Settlement", "поселок": "Settlement",
    "магазин": "Store", "супермаркет": "Supermarket", "гипермаркет": "Hypermarket", "кафе": "Cafe",
    "ресторан": "Restaurant", "театр": "Theater", "музей": "Museum", "библиотека": "Library", "кинотеатр": "Cinema",
    "церковь": "Church", "мечеть": "Mosque", "храм": "Temple", "собор": "Cathedral", "дворец": "Palace",
    "бассейн": "Pool", "центр": "Center", "район": "District", "комплекс": "Complex", "дом культуры": "House of Culture",
    "культуры и отдыха": "of Culture and Leisure", "площадка": "Ground", "детская": "Children's", "городской": "City",
    "городская": "City", "центральный": "Central", "центральная": "Central", "новый": "New", "старый": "Old",
    "пром зона": "Industrial Zone", "промзона": "Industrial Zone", "слобода": "Sloboda",
}.items(), key=lambda kv: -len(kv[0]))
WORDS_RE = [(re.compile(rf"(?<![\w-])(?:{re.escape(k)})(?![\w-])", re.I), v) for k, v in WORDS]

TR = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i", "й": "y",
      "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
      "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
      "ә": "a", "ө": "o", "ү": "u", "җ": "zh", "ң": "ng", "һ": "h"}
VOWELS = set("аеёиоуыэюяәөү")


def _word(w):
    """Transliterate one word, keeping its capitalization; -ый / -ий at the end -> -y."""
    lw = w.lower()
    if lw.endswith(("ый", "ий")) and len(lw) > 3:
        lw, tail = lw[:-2], "y"
    else:
        tail = ""
    out = []
    for i, ch in enumerate(lw):
        prev = lw[i - 1] if i else ""
        if ch == "е" and (not prev or prev in VOWELS or prev in "ьъ"):
            out.append("ye")
        else:
            out.append(TR.get(ch, ch))
    s = "".join(out) + tail
    if w[:1].isupper():
        s = s[:1].upper() + s[1:]
    if w.isupper() and len(w) > 1:
        s = s.upper()
    return s


def _ord(n):
    return "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def _translit(text):
    return re.sub(r"[А-Яа-яЁёӘәӨөҮүҖҗҢңҺһ]+", lambda m: _word(m.group(0)), text)


@lru_cache(maxsize=None)
def en(name):
    """English version of a place / street / district name. Latin text is returned as is."""
    if not isinstance(name, str) or not CYR.search(name):
        return name
    s = name.strip()
    if s in EXACT:
        return EXACT[s]
    # composite names: "Магнит · улица Ленина", "Мега / Кольцо" — each part on its own
    for sep in (" · ", " / ", " — ", ", "):
        if sep in s:
            return sep.join(en(p) for p in s.split(sep))
    s = s.replace("«", '"').replace("»", '"').replace("„", '"').replace("“", '"')
    s = re.sub(r"№\s*", "No. ", s)
    s = re.sub(r"\b(\d+)-(?:й|я|е|ой|ий|ая|ый|го)(?![\w])", lambda m: m.group(1) + _ord(int(m.group(1))), s)
    suffix = []
    if METRO_RE.match(s):
        s = METRO_RE.sub("", s)
        suffix.append("Metro")
    for rx, word in STREET_RE:
        if rx.search(s):
            s = rx.sub("", s, count=1)
            suffix.insert(0, word)
            break
    for rx, word in WORDS_RE:
        s = rx.sub(word, s)
    s = _translit(s)
    s = re.sub(r"\s+", " ", " ".join([s.strip(), *suffix])).strip()
    s = re.sub(r'"\s+', '"', s) if s.count('"') == 1 else s
    return s[:1].upper() + s[1:]


def en_tree(obj):
    """Apply en() to every string (and dict key) in a JSON tree."""
    if isinstance(obj, dict):
        return {en(k): en_tree(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [en_tree(v) for v in obj]
    return en(obj)


def apply(root=Path(__file__).resolve().parent):
    """Rewrite the built data files with English names."""
    files = [root / "data.json", root / "weather.json", *sorted((root / "cities").glob("*.json")),
             *sorted((root / "cities" / "scenarios").glob("*.json"))]
    left = 0
    for f in files:
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8")
        if not CYR.search(text):
            continue
        data = en_tree(json.loads(text))
        pretty = f.name == "index.json"
        out = json.dumps(data, ensure_ascii=False, indent=(2 if f.parent.name == "scenarios" else 1) if pretty else None)
        f.write_text(out + ("\n" if pretty else ""), encoding="utf-8")
        rest = len(CYR.findall(out))
        left += rest
        print(f"{f.relative_to(root)}: {'ok' if not rest else f'{rest} Cyrillic letters left'}")
    return left


if __name__ == "__main__":
    if sys.argv[1:] == ["apply"]:
        sys.exit(1 if apply() else 0)
    for arg in sys.argv[1:]:
        print(en(arg))
