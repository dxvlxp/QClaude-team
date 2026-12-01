# Результаты на benchmarks_v2 (02.12.2026)

Наш решатель `planner/bench.py` против greedy из `benchmarks_v2/benchmark.py` на всех 1000 сценариях (331 easy, 330 medium, 330 hard, 9 контрольных). Каждое решение проверено официальным оценщиком. Средние по полным (complete) решениям. Сначала complete, затем `distance_km`, затем `makespan_minutes`. Таблицы не смешиваем (docs/uniform_rules_for_everyone.txt).

Таблица 1 — полные решения (явные edge_ids)
| сложность | метод | complete | ср. км | ср. makespan, мин | ошибки |
|---|---|---|---|---|---|
| easy | greedy | 331/331 | 18.39 | 25.0 | 0 |
| easy | ours | 331/331 | 8.27 | 15.2 | 0 |
| medium | greedy | 330/330 | 71.80 | 61.8 | 0 |
| medium | ours | 330/330 | 22.26 | 34.0 | 0 |
| hard | greedy | 330/330 | 216.46 | 112.1 | 0 |
| hard | ours | 330/330 | 52.64 | 67.5 | 0 |
| edge | greedy | 9/9 | 2.96 | 5.3 | 0 |
| edge | ours | 9/9 | 2.80 | 5.8 | 0 |

Таблица 2 — только планы остановок (маршрутизатор оценщика)
| сложность | метод | complete | ср. км | ср. makespan, мин | ошибки |
|---|---|---|---|---|---|
| easy | greedy | 331/331 | 18.39 | 25.0 | 0 |
| easy | ours | 331/331 | 8.38 | 15.2 | 0 |
| medium | greedy | 330/330 | 71.80 | 61.8 | 0 |
| medium | ours | 330/330 | 22.35 | 33.9 | 0 |
| hard | greedy | 330/330 | 216.46 | 112.1 | 0 |
| hard | ours | 330/330 | 52.85 | 67.3 | 0 |
| edge | greedy | 9/9 | 2.96 | 5.3 | 0 |
| edge | ours | 9/9 | 2.96 | 5.3 | 0 |

По сценариям (edge_ids): короче greedy 992, равно 8, длиннее 0 из 1000

Время решения на сценарий (8 процессов параллельно): easy ~0,4 с, medium ~2,5 с, hard ~8,7 с (медиана).

Воспроизвести: `python3 -m planner.bench run --out results/ours.csv --solutions results/solutions_ours`, затем `python3 -m planner.bench summary results/ours.csv`.

greedy — базовая эвристика; сравнение показывает улучшение относительно неё, но не доказывает оптимальность.
