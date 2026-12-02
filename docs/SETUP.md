# Как подключить и запустить проект

Пошаговая инструкция для нового участника: что установить, что откуда берётся, как запустить каждую часть и что делать, если что-то не работает.
Обзор проекта — [PROJECT.md](PROJECT.md). Следующая задача — [SCENARIO_GENERATOR.md](SCENARIO_GENERATOR.md).

## 1. Репозиторий и ветка

```bash
git clone https://github.com/dxvlxp/QClaude-team.git
```

```bash
cd QClaude-team && git checkout claude-plan
```

Рабочая ветка — `claude-plan`, основная — `main`. Для сдачи нужно зеркало в GitLab (ещё не сделано).

## 2. Что нужно на компьютере

| Что | Версия | Зачем | Обязательно? |
|---|---|---|---|
| Python | 3.10+ (проверено на 3.13; `.venv` — 3.12) | решатель, сервер, тесты, сборка данных | да |
| Браузер | Chrome, Safari или Firefox | сайт | да |
| Интернет | — | подложка карты и JS-библиотеки с CDN, сборка данных из OSM и Open-Meteo | да, для карты |
| Node.js | любая | только `node --check` для проверки синтаксиса скриптов страниц | нет |
| git | любая | — | да |

Решатель, сервер, тесты и `weather.py` используют **только стандартную библиотеку Python**: для них ничего ставить не нужно.

## 3. Запуск сайта и решателя (без установки пакетов)

```bash
python3 server.py
```

- http://localhost:8765 — карта (выбор города в шапке, `?city=<slug>`);
- http://localhost:8765/bench.html — бенчмарк (`?case=<id>` или загрузка своего Case JSON).

Другой порт: `python3 server.py --port 9000`. Сервер слушает только `127.0.0.1`.

Решить один сценарий и проверить его официальным оценщиком:

```bash
python3 -m planner.bench solve benchmarks_v2/cases/hard_daytime_s100.json -o sol.json
```

```bash
python3 benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/hard_daytime_s100.json sol.json
```

Весь набор (1000 сценариев, 8 процессов, ~15 минут) и сводка:

```bash
python3 -m planner.bench run --out results/ours.csv --solutions results/solutions_ours
```

```bash
python3 -m planner.bench summary results/ours.csv
```

Флаги прогона: `--cases <папка>` (свой набор), `--workers N`, `--limit N` (первые N сценариев).

## 4. Сборка данных карты (нужен `.venv` с OSMnx)

Нужно только если меняете города, зоны или план. Готовые данные уже лежат в репо (`mockup/data.json`, `mockup/cities/`).

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install osmnx==2.2.0
```

OSMnx подтянет NetworkX, GeoPandas, Shapely, pyproj, pandas, NumPy и requests (проверенные версии — в [PROJECT.md §8](PROJECT.md#8-библиотеки-сервисы-и-данные)).

Собрать город (slug: `kazan`, `yoshkar-ola`, `nizhnekamsk`, `almetyevsk`, `elabuga`, `baltasi`) или все сразу:

```bash
.venv/bin/python mockup/build_city.py kazan
```

```bash
.venv/bin/python mockup/build_city.py all
```

Дописать границы районов в уже собранные города (без пересборки, ~2 мин на все из кэша OSM):

```bash
.venv/bin/python mockup/build_city.py shapes all
```

Погода для города (или `all`):

```bash
.venv/bin/python mockup/weather.py kazan
```

Старая карта Казани в масштабе ТЗ (`mockup/data.json`, её использует `planner/demo.py`):

```bash
.venv/bin/python mockup/build_data.py
```

Что получается:

| Файл | Что внутри |
|---|---|
| `mockup/cities/<slug>.json` | граф улиц, пробки по классам дорог, парковки (зоны), самокаты, фургоны с маршрутами, ДТП, метрики |
| `mockup/cities/<slug>.weather.json` | прогноз на 48 ч по сетке точек над городом |
| `mockup/cities/index.json` | список собранных городов для селекта |

Новый город: добавить строку в `CITIES` в `mockup/build_city.py` (название, запрос OSM, население, самокаты, зоны, фургоны, минимальное расстояние между зонами), собрать город и погоду. Самокатов не больше 500, иначе страница тормозит.

## 5. Внешние сервисы

Ключи API и регистрация не нужны.

| Сервис | Где используется | Когда |
|---|---|---|
| OpenStreetMap через Overpass API (OSMnx) | граф дорог, парковки, районы | при сборке; кэш в `mockup/.cache/` |
| Nominatim | граница города по названию | при сборке |
| Open-Meteo | прогноз погоды | при сборке `weather.py` |
| unpkg (CDN) | deck.gl 9.1.4, MapLibre GL 4.7.1 | при открытии `index.html` |
| CARTO, OpenFreeMap, Esri | подложки, шрифты, 3D-здания, спутник | при открытии `index.html` |

`bench.html` работает без внешних библиотек.

## 6. Тесты

```bash
python3 -m unittest planner.test_bench planner.test_planner
```

```bash
cd benchmarks_v2 && python3 -m unittest test_benchmark
```

Проверка синтаксиса скриптов страницы (если поставлен Node.js):

```bash
python3 -c "import re;s=open('mockup/index.html',encoding='utf-8').read();open('/tmp/page.js','w').write('\n'.join(re.findall(r'<script>(.*?)</script>',s,re.S)))" && node --check /tmp/page.js
```

## 7. Claude Code

`.claude/launch.json` запускает сервер для встроенного браузера (`python3 server.py --port 8765`).

Рабочие планы — в `.claude/tasks/`:
- `scooter-rebalancing.md` — основная задача;
- `cities.md` — города;
- `scenario-generator.md` — генератор сценариев.

Их обновляют после каждого важного решения.

## 8. Частые проблемы

| Что видно | Почему | Что делать |
|---|---|---|
| Страница показывает старую версию | браузер взял файл из кэша | сервер уже шлёт `Cache-Control: no-cache`; перезапустить сервер и обновить с Shift |
| `Address already in use` | порт 8765 занят прошлым сервером | остановить его или запустить с `--port 9000` |
| Сборка города падает с `413` от Overpass | слишком детальная граница города в запросе | уже обходится через упрощённую границу (`area()` в `build_city.py`); если всплыло на новом городе — увеличить `simplify` |
| Сборка города идёт 5–6 минут | очередь Overpass | ждать; повторная сборка берётся из кэша `mockup/.cache/` |
| «не собраны: …» в конце `build_city.py all` | сеть или Overpass уронили один город | запустить для него ещё раз, остальные уже собраны |
| Прогноз «закончился» на карте | прогноз берётся с часа сборки на 48 ч вперёд | перед демо перезапустить `weather.py` |
| Состояние карты странное после правок | страница хранит вид в `localStorage` | открыть с `?reset` |
| Пустая карта, ошибки CDN в консоли | нет интернета или CDN недоступен | карте нужен интернет; `bench.html` работает без него |

## 9. Правила команды

- Коммит и пуш — когда договорились; ветка `claude-plan`.
- `benchmarks_v2/` и `visualizer/` — общий код курса, не правим.
- Большие сгенерированные файлы решений (`results/solutions_ours/`, `results/run.log`) и `.venv/`, `mockup/.cache/` — в `.gitignore`.
- Чужая функциональность перечислена в [PROJECT.md §9](PROJECT.md#9-чужая-функциональность-для-слайда) — для слайда.
