"""Apply a closure to one baseline plan at simulation time (seconds)."""
from .routing import Router


def replan_remaining(router: Router, baseline, event_time, blocked):
    """An already entered road may be exited. Roads closed before entry are forbidden."""
    if event_time < 0:
        raise ValueError("Negative event time")
    vans = []
    for original in baseline["vans"]:
        updated = []
        now = 0
        for leg in original:
            path = leg["path"]
            service = leg["t_dep"] - leg["t_arr"]
            if leg["t_arr"] <= event_time:
                updated.append(leg.copy())
                now = leg["t_dep"]
                continue
            cut = 0
            metres = 0
            while cut + 1 < len(path) and now < event_time:
                a, b = path[cut:cut + 2]
                length, duration = router.neighbours[a][b]
                now += duration
                metres += length
                cut += 1
            remaining = path[cut:]
            if any(edge in blocked for edge in zip(remaining, remaining[1:])):
                seconds, length, remaining = router.path(path[cut], path[-1], blocked)
                now += seconds
                metres += length
            else:
                for a, b in zip(remaining, remaining[1:]):
                    length, duration = router.neighbours[a][b]
                    now += duration
                    metres += length
            updated.append(dict(leg, path=tuple(path[:cut]) + tuple(remaining), metres=metres,
                                t_arr=now, t_dep=now + service))
            now += service
        vans.append(updated)
    return dict(vans=vans, distance_km=round(sum(l["metres"] for v in vans for l in v) / 1000, 3),
                makespan_seconds=round(max((v[-1]["t_dep"] for v in vans if v), default=0), 2))
