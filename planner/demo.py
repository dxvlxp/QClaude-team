"""Run from repository root: python -m planner.demo [--kazan] [--seed 42]."""
import argparse
import json

from .optimizer import evaluate, greedy, optimize
from .routing import Router


def offline():
    positions = {i: (i % 4, i // 4) for i in range(8)}
    edges = []
    for a, (x, y) in positions.items():
        for b, (xx, yy) in positions.items():
            if abs(xx - x) + abs(yy - y) == 1:
                metres = 700 + (a + b) * 25
                edges.append((a, b, metres, metres / 9))
    zones = {0: (42, 26), 2: (15, 29), 4: (37, 26), 5: (25, 25),
             6: (18, 31), 7: (23, 23)}
    return Router(positions, edges), zones, [1, 3], 3600


def kazan():
    from mockup import build_data as mock
    graph = mock.load_graph()
    positions = {n: info["pos"] for n, info in graph.nodes(data=True)}
    edges = [(a, b, data["length"], data["tt"]) for a, b, data in graph.edges(data=True)]
    # Explicit scenario change: allocate the 13 excess scooters to morning hubs.
    extra = {"Railway Station": 4, "Kazan Federal University": 3, "Kozya Sloboda Metro": 3, "Severny Station Metro": 3}
    zones = {}
    for name, _, lat, lon, current, target in mock.ZONES:
        node = mock.nearest(graph, lat, lon)
        if node in zones:
            raise ValueError("Two zones map to one intersection; use distinct zone IDs")
        zones[node] = current, target + extra.get(name, 0)
    starts = [mock.nearest(graph, lat, lon) for _, _, lat, lon in mock.VANS]
    return Router(positions, edges), zones, starts, 8 * 3600


def report(router, starts, routes, service):
    distance, end = evaluate(router, starts, routes, service)
    vans = []
    for start, jobs in zip(starts, routes, strict=True):
        legs = []
        time = load = 0
        for src, dst, qty in jobs:
            for action, node, change in (("pickup", src, qty), ("drop", dst, -qty)):
                seconds, metres, path = router.path(start, node)
                arrival = time + seconds
                time = arrival + service
                load += change
                legs.append(dict(zone_node=node, action=action, qty=qty, path=path,
                                 t_arr=arrival, t_dep=time, load_after=load, metres=metres))
                start = node
        vans.append(legs)
    return dict(distance_km=round(distance / 1000, 3), makespan_seconds=round(end, 2), vans=vans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kazan", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    router, zones, starts, deadline = kazan() if args.kazan else offline()
    service = 90
    initial = greedy(router, zones, starts, service=service)
    best = optimize(router, starts, initial, deadline, service=service, seed=args.seed)
    print(json.dumps(dict(seed=args.seed, deadline_seconds=deadline,
                          greedy=report(router, starts, initial, service),
                          optimized=report(router, starts, best, service)), indent=2))


if __name__ == "__main__":
    main()
