"""Checks for planner.bench on benchmarks_v2 cases: python3 -m unittest planner.test_bench"""

from pathlib import Path
import unittest

from planner import bench

CASES = Path(__file__).resolve().parent.parent / "benchmarks_v2" / "cases"


class BenchTest(unittest.TestCase):
    def test_control_cases_complete_with_edge_ids(self):
        for path in sorted(CASES.glob("edge_*.json")):
            case = bench.B.read_json(path)
            out = bench.solve(case)
            with self.subTest(case=case["id"]):
                self.assertTrue(out["result"]["complete"])
                for route in out["solution"]["routes"]:
                    self.assertTrue(all("edge_ids" in s for s in route["stops"]))
                self.assertLessEqual(out["result"]["distance_km"], out["greedy_result"]["distance_km"] + 1e-9)

    def test_beats_greedy_on_easy(self):
        case = bench.B.read_json(CASES / "easy_daytime_s11.json")
        out = bench.solve(case)
        self.assertTrue(out["result"]["complete"])
        self.assertLess(out["result"]["distance_km"], out["greedy_result"]["distance_km"])

    def test_leg_respects_closure_time(self):
        case = bench.B.read_json(CASES / "edge_closure_detour.json")
        net = bench.Net(case)
        closed = {e for ev in case["events"] for e in ev["edge_ids"]}
        for s in range(len(net.ids)):
            for t in range(len(net.ids)):
                leg = net.leg(s, t, net.last_close)
                if leg:
                    self.assertFalse(closed & set(leg[2]))


if __name__ == "__main__":
    unittest.main()
