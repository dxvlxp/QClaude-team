# QClaude — ребалансировка электросамокатов (хакатон Intro to AI)

Фургоны перевозят самокаты из зон с избытком в зоны с дефицитом к следующему периоду суток, минимизируя общий пробег и перестраивая маршрут при перекрытии дороги.

```bash
python3 server.py
```

- http://localhost:8765/bench.html — **Бенчмарк**: сценарии benchmarks_v2, наш решатель против greedy, маршрутные листы
- http://localhost:8765 — **Карта Казани**: интерактивный макет

На 1000 сценариях общего бенчмарка: 1000/1000 полных решений, пробег hard 216,5 → 52,6 км в среднем.

📖 Полная документация: [docs/PROJECT.md](docs/PROJECT.md) · как подключить и запустить: [docs/SETUP.md](docs/SETUP.md) · дизайн-система для презентации: [mockup/design/](mockup/design/DESIGN.md) (витрина — http://localhost:8765/design/) · следующая задача — генератор сценариев и свои бенчмарки: [docs/SCENARIO_GENERATOR.md](docs/SCENARIO_GENERATOR.md) · ТЗ: [HACKATHON_RU.md](HACKATHON_RU.md) · результаты: [docs/benchmark_results.md](docs/benchmark_results.md)
