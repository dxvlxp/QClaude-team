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
