from unittest import TestCase

from .demo import offline, report
from .optimizer import evaluate, greedy, optimize


class PlannerTests(TestCase):
    def test_astar_matches_dijkstra_and_reacts_to_closure(self):
        router, _, _, _ = offline()
        for start in router.positions:
            for end in router.positions:
                self.assertAlmostEqual(router.path(start, end)[0],
                                       router.path(start, end, dijkstra=True)[0])
        blocked = {(0, 1), (1, 0)}
        detour = router.path(0, 1, blocked)
        self.assertGreater(detour[0], router.path(0, 1)[0])
        self.assertFalse(blocked.intersection(zip(detour[2], detour[2][1:])))
        self.assertAlmostEqual(detour[0], router.path(0, 1, blocked, dijkstra=True)[0])

    def test_balance_capacity_deadline_and_distance(self):
        router, zones, starts, deadline = offline()
        initial = greedy(router, zones, starts)
        for seed in (0, 42, 99):
            best = optimize(router, starts, initial, deadline, seed=seed)
            output = report(router, starts, best, 90)
            self.assertLessEqual(evaluate(router, starts, best, 90)[0],
                                 evaluate(router, starts, initial, 90)[0])
            self.assertLessEqual(output["makespan_seconds"], deadline)
            stock = {node: current for node, (current, _) in zones.items()}
            events = []
            for legs in output["vans"]:
                load = 0
                for leg in legs:
                    delta = leg["qty"] if leg["action"] == "pickup" else -leg["qty"]
                    load += delta
                    self.assertEqual(leg["load_after"], load)
                    self.assertTrue(0 <= load <= 10)
                    events.append((leg["t_arr"], leg["zone_node"], delta))
                self.assertEqual(load, 0)
            for _, zone, change in sorted(events):
                stock[zone] -= change
                self.assertGreaterEqual(stock[zone], 0)
            self.assertEqual(stock, {n: t for n, (_, t) in zones.items()})

    def test_replan_after_pickup(self):
        from .replan import replan_remaining
        router, _, _, _ = offline()
        base = report(router, [0], [[(0, 2, 8)]], 90)
        pickup, delivery = base["vans"][0]
        # Closure arrives mid-edge 0->1, after pickup. Block the next road.
        updated = replan_remaining(router, base, 100, {(1, 2)})
        first, last = updated["vans"][0]
        self.assertEqual(first, pickup)
        self.assertEqual(first["load_after"], 8)
        self.assertEqual(last["path"][:2], (0, 1))
        self.assertNotIn((1, 2), list(zip(last["path"], last["path"][1:])))
        self.assertEqual(last["load_after"], 0)
        self.assertGreater(last["t_arr"], delivery["t_arr"])
        self.assertEqual(delivery["path"], (0, 1, 2))

    def test_rejects_unbalanced_targets(self):
        router, zones, starts, _ = offline()
        zones[0] = (42, 27)
        with self.assertRaisesRegex(ValueError, "sum of targets"):
            greedy(router, zones, starts)
