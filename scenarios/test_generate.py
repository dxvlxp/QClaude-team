from pathlib import Path
import unittest

from benchmarks_v2 import benchmark
from planner import bench
from scenarios.generate import create, read


class ScenarioTests(unittest.TestCase):
    def test_custom_fixtures_reproduce_and_complete(self):
        root = Path(__file__).parent / "benchmarks"
        for path in sorted(root.glob("*.spec.json")):
            with self.subTest(path=path.name):
                spec = read(path)
                case, _ = create(spec)
                self.assertEqual(case, create(spec)[0])
                self.assertEqual(case, read(path.with_name(path.name.replace(".spec.json", ".json"))))
                self.assertTrue(case["custom"])
                benchmark.validate_case(case)
                solved = bench.solve(case)
                self.assertTrue(benchmark.evaluate(case, solved["solution"])["complete"])

    def test_benchmark_ignores_start_clock(self):
        case, report = create({"id": "test", "mode": "benchmark", "start_clock": "23:00"})
        self.assertNotIn("start_seconds", case)
        self.assertIn("start_clock", report["ignored"])

    def test_rejects_capacity_outside_course_rules(self):
        with self.assertRaisesRegex(ValueError, "capacity 10"):
            create({"id": "test", "vans": {"capacity": 12}})

    def test_map_scenario_uses_editor_limits_and_city_streets(self):
        from scenarios.generate import solve
        spec = {"id": "test-big", "mode": "map", "city": "almetyevsk", "period": "evening", "start_clock": "18:00",
                "zones": {"source": "osm", "count": 12}, "scooters": {"total": 400, "imbalance": .2},
                "vans": {"count": 8, "capacity": 10, "starts": "spread"}}
        case, report = create(spec)
        self.assertEqual(len(case["trucks"]), 8)
        self.assertEqual(sum(s["available"] for s in case["stations"]), 400)
        self.assertTrue(set(report["shape"]) <= {e["id"] for e in case["edges"]})
        with self.assertRaisesRegex(ValueError, "150–200"):   # the course evaluator still refuses it on its own
            benchmark.validate_case(case)
        self.assertTrue(solve(case)["result"]["complete"])
        with self.assertRaisesRegex(ValueError, "150–200"):   # benchmark mode keeps the course rules
            create({**spec, "id": "test", "mode": "benchmark"})

    def test_manual_points_starts_and_closures(self):
        spec = {"id": "test-manual", "mode": "map", "city": "almetyevsk", "period": "evening",
                "zones": {"source": "manual", "count": 3, "points": [
                    {"lat": 54.9003, "lon": 52.2970, "name": "A", "type": "residential", "current": 30, "target": 10},
                    {"lat": 54.8900, "lon": 52.3200, "name": "B", "type": "transit", "current": 5, "target": 15},
                    {"lat": 54.9100, "lon": 52.2800, "name": "C", "type": "leisure", "current": 5, "target": 15}]},
                "scooters": {"total": 40},
                "vans": {"count": 2, "capacity": 10, "starts": [{"lat": 54.9, "lon": 52.3}, {"lat": 54.895, "lon": 52.31}]},
                "closures": [{"street": "Lenina Street", "at_minute": 0}, {"street": "Lenina Street", "at_minute": 20}]}
        case, _ = create(spec)
        self.assertEqual([s["name"] for s in case["stations"]], ["A", "B", "C"])
        self.assertFalse(any(e.get("name") == "Lenina Street" for e in case["edges"]))   # closed from minute 0: removed
        with self.assertRaisesRegex(ValueError, "No road named"):
            create({**spec, "closures": [{"street": "Nowhere Street", "at_minute": 5}]})

    def test_errors_say_what_is_wrong_and_where(self):
        from scenarios.generate import ScenarioError
        spec = {"id": "test-errors", "mode": "map", "city": "almetyevsk", "period": "evening",
                "zones": {"source": "osm", "count": 8}, "scooters": {"total": 120, "imbalance": .3},
                "vans": {"count": 3, "capacity": 10, "starts": "spread"},
                "closures": [{"street": "Sovetskaya Street", "at_minute": 0}, {"street": "Shevchenko Street", "at_minute": 30}]}
        with self.assertRaises(ScenarioError) as cut:
            create(spec)
        self.assertIn("cut off by closures", cut.exception.title)
        self.assertIn("Shevchenko Street", cut.exception.focus["streets"])
        self.assertTrue(cut.exception.focus["points"])
        with self.assertRaisesRegex(ScenarioError, "only 15 parking spots"):
            create({**spec, "closures": [], "zones": {"source": "osm", "count": 40}})

    def test_saved_library_scenarios_still_build(self):
        from scenarios.generate import solve
        for path in sorted((Path(__file__).parent / "library").glob("*.spec.json")):
            with self.subTest(path=path.name):
                case, _ = create(read(path))
                self.assertTrue(solve(case)["result"]["complete"])

