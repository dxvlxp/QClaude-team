# Scenario generator

From the repository root, run `python -B server.py` and open `http://127.0.0.1:8765/scenario.html`. The editor saves settings and offers links to the map and benchmark. The selection below the map is separate from the city selection. The editor accepts advanced options and manual points in its JSON field.

## Rebuild and evaluate the custom suite

```bash
python -B -m scenarios.generate scenarios/benchmarks/custom_grid_easy.spec.json
python -B -m scenarios.generate scenarios/benchmarks/custom_grid_rain.spec.json
python -B -m scenarios.generate scenarios/benchmarks/custom_grid_high_demand.spec.json
python -B -m planner.bench run --cases scenarios/benchmarks --workers 1 --out results/custom.csv
python -B -m planner.bench summary results/custom.csv
python -B -m unittest scenarios.test_generate
```

| Case | Variation |
|---|---|
| `custom_grid_easy` | 160 scooters, two vans, no traffic model |
| `custom_grid_rain` | 180 scooters, local rain and a road closed in both directions |
| `custom_grid_high_demand` | 200 scooters, 47% initial imbalance and two seeded closures |

The generator validates each case and requires a complete result before saving it through the CLI or editor. Custom cases use the `custom_` prefix and carry their generator version and seed. Their outputs belong in `results/custom.csv`. The official ZIP is archived under `docs/course-benchmarks/`. The existing shared evaluator and course cases are used as supplied.

## Settings and dependencies

- Use `city: null` for a seeded grid. A city slug uses the optional OSMnx stack already documented in [Setup](../docs/SETUP.md). It builds from the OSM road cache and uses cached city parking data when present. A fresh upstream OSM snapshot can change city results even with the same seed.
- Choose `zones.source` from `grid`, `osm`, `manual`, or `mixed`. In the JSON editor, enter manual points as `node_id`, `x_km/y_km` or, for a city, `lat/lon`. For a real city, click the editor map to add a point. The JSON field also supports coordinates without opening the map.
- Traffic is `off`, `model` or `custom`. Custom multipliers are keyed by road class and period. A rain or snow preset can be restricted to an x-coordinate band with `front_x_km`. For a cached forecast, set `weather.mode` to `forecast` and `weather.hour` to one timestamp from the cached city file. Road weights use the weather snapshot at departure.
- Closures may list directed `edge_ids`, an OSM street name, or `random: true`. Seeded closures sample roads that preserve reachability.
- Editor-created map cases are saved locally in `scenarios/saved`. Custom cases and their source specs are kept in `scenarios/benchmarks`. The benchmark report lists presentation options that scoring ignores.
- `mockup/scenario-tokens.css` records the existing map and benchmark colour, typography, radius and spacing treatments for the editor.
