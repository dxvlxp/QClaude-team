"""Greedy construction and seeded simulated annealing over pickup/drop jobs."""
from math import exp
from random import Random


def greedy(router, zones, starts, capacity=10, service=90):
    if not starts or capacity <= 0 or service < 0:
        raise ValueError("Invalid fleet or service time")
    if any(type(n) is not int or n < 0 for pair in zones.values() for n in pair):
        raise ValueError("Stocks and targets must be nonnegative integers")
    delta = {node: current - target for node, (current, target) in zones.items()}
    if sum(delta.values()):
        raise ValueError("City stock must equal the sum of targets")
    routes = [[] for _ in starts]
    positions = list(starts)
    clocks = [0] * len(starts)
    while any(q > 0 for q in delta.values()):
        # Use the earliest available van; rank complete pickup/drop trips by distance.
        van = min(range(len(starts)), key=clocks.__getitem__)
        choices = []
        for src, surplus in delta.items():
            if surplus <= 0:
                continue
            approach = router.path(positions[van], src)
            for dst, deficit in delta.items():
                if deficit >= 0:
                    continue
                delivery = router.path(src, dst)
                qty = min(capacity, surplus, -deficit)
                choices.append(((approach[1] + delivery[1]) / qty, src, dst, qty,
                                approach[0] + delivery[0] + 2 * service))
        _, src, dst, qty, duration = min(choices)
        routes[van].append((src, dst, qty))
        delta[src] -= qty
        delta[dst] += qty
        positions[van] = dst
        clocks[van] += duration
    return routes


def evaluate(router, starts, routes, service):
    total = 0
    finish = []
    for start, route in zip(starts, routes, strict=True):
        now = 0
        for pickup, drop, _ in route:
            for dest in (pickup, drop):
                seconds, metres, _ = router.path(start, dest)
                total += metres
                now += seconds + service
                start = dest
        finish.append(now)
    return total, max(finish)


def optimize(router, starts, initial, deadline, *, service=90, seed=42, iterations=2000):
    """Return best feasible assignment found. A job always moves as an intact pair."""
    rng = Random(seed)
    current = [row.copy() for row in initial]
    distance, elapsed = evaluate(router, starts, current, service)
    if elapsed > deadline:
        raise ValueError("Greedy seed misses deadline; feasible seed required")
    best, best_score = current, (distance, elapsed)
    initial_temperature = max(1, distance * 0.05)
    for step in range(iterations):
        occupied = [i for i, route in enumerate(current) if route]
        if not occupied:
            break
        proposal = [row.copy() for row in current]
        source = rng.choice(occupied)
        job = proposal[source].pop(rng.randrange(len(proposal[source])))
        dest = rng.randrange(len(proposal))
        proposal[dest].insert(rng.randrange(len(proposal[dest]) + 1), job)
        candidate, end = evaluate(router, starts, proposal, service)
        if end > deadline:
            continue
        temp = initial_temperature * (0.001 ** (step / max(iterations - 1, 1)))
        if candidate <= distance or rng.random() < exp((distance - candidate) / temp):
            current, distance = proposal, candidate
            if (candidate, end) < best_score:
                best, best_score = current, (candidate, end)
    return best
