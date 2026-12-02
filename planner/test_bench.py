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

    def test_reroute_log_matches_guide_example(self):
        case = bench.B.read_json(CASES / "edge_closure_detour.json")
        log = bench.reroutes(case, bench.solve(case)["solution"])["reroutes"]
        self.assertEqual(log, [{"at_minute": 2.0, "truck_id": "v0", "node_id": "X", "station_id": "d",
                                "closed_edge_ids": ["X_D", "D_X"], "old_edge_ids": ["X_D"],
                                "new_edge_ids": ["X_C", "C_D"]}])

    def test_reroute_log_counts_like_evaluator_router(self):
        for path in sorted(CASES.glob("edge_*.json")):
            case = bench.B.read_json(path)
            sol = bench.solve(case)["solution"]
            with self.subTest(case=case["id"]):
                routed = bench.B.evaluate(case, bench.strip_edges(sol))["reroute_count"]
                self.assertEqual(len(bench.reroutes(case, sol)["reroutes"]), routed)

    def test_ruin_recreate_keeps_routes_feasible_and_balanced(self):
        import random
        case = bench.B.read_json(CASES / "hard_night_s73.json")
        pb = bench.Problem(case)
        routes = pb.from_solution(bench.B.greedy(case))
        net = lambda rs: sorted((s, sum(q for r in rs for t, q in r if t == s)) for s in {t for r in rs for t, _ in r})
        rnd = random.Random(3)
        for mode in ("trip", "pair"):
            for _ in range(100):
                ch = bench.ruin_recreate(pb, routes, rnd, mode=mode)
                if not ch:
                    continue
                new = [bench.normalize(ch.get(i, r)) for i, r in enumerate(routes)]
                with self.subTest(mode=mode):
                    self.assertTrue(all(bench.feasible(r) for r in new))
                    self.assertEqual(net(new), net(routes))


if __name__ == "__main__":
    unittest.main()
