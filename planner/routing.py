"""Directed road graph. Distances in metres, travel times in seconds."""
from heapq import heappop, heappush
from math import dist, inf, isfinite


class Router:
    def __init__(self, positions, edges):
        self.positions = dict(positions)
        self.neighbours = {node: {} for node in positions}
        self.cache = {}
        ratios = []
        for a, b, metres, seconds in edges:
            if not (isfinite(metres) and isfinite(seconds) and metres >= 0 and seconds > 0):
                raise ValueError("Invalid road length or travel time")
            if b in self.neighbours[a]:
                raise ValueError("Collapse parallel roads before creating Router")
            self.neighbours[a][b] = (metres, seconds)
            span = dist(positions[a], positions[b])
            if span:
                ratios.append(seconds / span)
        # Triangle inequality: this scale is a lower bound on every road.
        self.seconds_per_unit = min(ratios, default=0)

    def path(self, start, goal, blocked=frozenset(), *, dijkstra=False):
        key = (start, goal, frozenset(blocked), dijkstra)
        if key in self.cache:
            return self.cache[key]
        cost = {start: 0}
        parent = {}
        queue = [(0, 0, start)]
        while queue:
            _, elapsed, node = heappop(queue)
            if elapsed != cost[node]:
                continue
            if node == goal:
                path = [goal]
                while path[-1] != start:
                    path.append(parent[path[-1]])
                path.reverse()
                length = sum(self.neighbours[a][b][0] for a, b in zip(path, path[1:]))
                result = (elapsed, length, tuple(path))
                self.cache[key] = result
                return result
            for nxt, (_, travel) in self.neighbours[node].items():
                arrival = elapsed + travel
                if (node, nxt) in blocked or arrival >= cost.get(nxt, inf):
                    continue
                cost[nxt] = arrival
                parent[nxt] = node
                estimate = 0 if dijkstra else dist(self.positions[nxt], self.positions[goal]) * self.seconds_per_unit
                heappush(queue, (arrival + estimate, arrival, nxt))
        raise ValueError(f"No available path from {start} to {goal}")
