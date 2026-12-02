"""Real-time re-planning for benchmarks_v2 cases: a road closes while the vans drive.

    replan(case, solution, minute, closed_edge_ids) -> dict

1. Replay the current plan with the official evaluator and take each van's state
   at `minute`: stops already served, load on board, where it is. A van in the
   middle of a road finishes that road first (it cannot turn round), so its new
   plan starts at the end of that road.
2. Add the closure to the case as an event at `minute` (closures already in the
   case stay as they are).
3. Keep what is done. For the stops left, try a shorter order per van (same
   stops and amounts, load must stay within 0..capacity) and give every leg a new
   shortest-km path that only enters a road before it closes (planner.bench.Net).
4. Replay the merged plan (before `minute` unchanged, after it new) with the
   official evaluator on the case with the new closure. The answer has the new
   solution, its metrics next to the old ones and a reroute log for the
   visualizer.

What it does not do (on purpose, it has to answer in a fraction of a second):
stops are not moved between vans, and the amounts stay as planned. If the closed
road was the only way to a station, the call fails with a message saying so,
instead of returning a plan the evaluator would reject. Several closures in a row
are applied one after another, each on the plan the previous one produced
(server.py /api/replan-map). Full description: docs/ALGORITHM.md.
"""

import copy
import math

from planner import bench
from planner.bench import B, CAP, EPS, Net

MIN_MINUTE = 1e-3   # the evaluator wants closure minutes > 0


def _metrics(res):
    return {k: res[k] for k in ("complete", "unmet_target", "distance_km", "makespan_minutes", "vehicle_minutes")}


def with_closure(case, minute, edge_ids):
    """Copy of the case with one more closure event."""
    out = copy.deepcopy(case)
    ids = list(dict.fromkeys(edge_ids))
    roads = {e["id"] for e in case["edges"]}
    bad = [e for e in ids if e not in roads]
    if bad:
        raise ValueError(f"Unknown road: {', '.join(bad)}")
    if not ids:
        raise ValueError("No road to close")
    if minute >= case["deadline_minutes"]:
        raise ValueError("The closure is after the deadline")
    out["events"] = out["events"] + [{"at_minute": max(MIN_MINUTE, minute), "edge_ids": ids}]
    return out


def states_at(case, solution, minute):
    """Each van's state at `minute` from the official replay of `solution`.

    Returns {truck_id: {node, at, load, done, left, leg_done}}:
      node / at  - where and when the van can take a new path (end of the road it is on);
      done       - stops served by then (original dicts, with their edge_ids);
      left       - stops still to serve, as [station_id, signed amount];
      leg_done   - roads of the current leg already driven (or being driven) by then.
    """
    res = B.evaluate(case, solution)
    edges = {e["id"]: e for e in case["edges"]}
    start = {t["id"]: t["start_node_id"] for t in case["trucks"]}
    stops = {r["truck_id"]: r["stops"] for r in solution["routes"]}
    out = {}
    for route in res["routes"]:
        tid = route["truck_id"]
        visits = route["visits"]
        n_done = sum(1 for v in visits if v["at_minute"] <= minute + EPS)
        trav = route["traversals"]
        # roads entered by `minute`: the van is on, or past, all of them
        k = sum(1 for x in trav if x["depart_minute"] < minute - EPS)
        if k:
            node, at = edges[trav[k - 1]["edge_id"]]["to"], max(minute, trav[k - 1]["arrive_minute"])
        else:
            node, at = start[tid], minute
        prev_edges = visits[n_done - 1]["edges_traversed"] if n_done else 0
        own = stops.get(tid, [])
        out[tid] = {
            "node": node, "at": at,
            "load": visits[n_done - 1]["load_after"] if n_done else 0,
            "done": own[:n_done],
            "left": [[s["station_id"], s.get("pickup", 0) - s.get("drop", 0)] for s in own[n_done:]],
            "leg_done": route["edge_ids"][prev_edges:k],
        }
    return out, res


def _order_km(D, node_of, start, load, left, cap=CAP):
    """Static km of a stop order, or inf when the load leaves 0..cap."""
    km, p = 0.0, start
    for sid, q in left:
        load += q
        if load < 0 or load > cap:
            return math.inf
        n = node_of[sid]
        km += D[p][n]
        p = n
    return km if load == 0 else math.inf


def better_order(net, node_of, start, load, left, cap=CAP):
    """Relocate / swap descent over the stops left (same stops and amounts)."""
    D = net.D
    best = [list(s) for s in left]
    cost = _order_km(D, node_of, start, load, best, cap)
    improved = True
    while improved and len(best) > 1:
        improved = False
        for i in range(len(best)):
            for j in range(len(best)):
                if i == j:
                    continue
                for kind in ("move", "swap"):
                    cand = [list(s) for s in best]
                    if kind == "move":
                        cand.insert(j, cand.pop(i))
                    else:
                        cand[i], cand[j] = cand[j], cand[i]
                    c = _order_km(D, node_of, start, load, cand, cap)
                    if c < cost - 1e-9:
                        best, cost, improved = cand, c, True
    return best


def replan(case, solution, minute, closed_edge_ids):
    """Re-plan every van from `minute`, when `closed_edge_ids` close at that minute.

    Builds the plan twice, keeping each van's stop order and with a shorter order,
    and returns the better one the official evaluator accepts."""
    old = B.evaluate(case, solution)
    if minute >= old["makespan_minutes"] - EPS:
        raise ValueError("All vans have finished by then: nothing to re-plan")
    new_case = with_closure(case, minute, closed_edge_ids)
    states, _ = states_at(case, solution, minute)
    net = Net(new_case, sources=[s["node_id"] for s in case["stations"]] + [st["node"] for st in states.values()])
    closed = set(new_case["events"][-1]["edge_ids"])
    best, err = None, None
    for reorder in (True, False):
        try:
            sol, log = _build(case, solution, states, net, closed, minute, reorder)
            res = B.evaluate(new_case, sol)
        except ValueError as e:
            err = err or e
            continue
        if best is None or bench.score(res) < bench.score(best[1]):
            best = (sol, res, log)
    if best is None:
        raise err
    sol, new, log = best
    return {"case": new_case, "solution": sol, "result": new, "before": _metrics(old),
            "after": _metrics(new), "reroutes": {"reroutes": log}, "minute": minute,
            "closed_edge_ids": sorted(closed)}


def _build(case, solution, states, net, closed, minute, reorder):
    """Merged plan: each van's done stops as they were, then its stops left (in a new
    order when `reorder`) with new paths from where it is at `minute`. The first new
    leg starts with the roads the van already drove on its current leg, so the stop's
    edge_ids still run from the previous stop. Also returns the reroute log: one entry
    per van whose remaining path used a closed road or whose stop order changed."""
    ix = net.ix
    node_of = {s["id"]: ix[s["node_id"]] for s in case["stations"]}
    cap = {t["id"]: t.get("capacity", CAP) for t in case["trucks"]}
    names = {s["id"]: s.get("name") for s in case["stations"]}
    routes, log = [], []
    for route in solution["routes"]:
        tid = route["truck_id"]
        st = states[tid]
        stops = [dict(s) for s in st["done"]]
        left = st["left"]
        if left and reorder:
            left = better_order(net, node_of, ix[st["node"]], st["load"], left, cap[tid])
        p, m = ix[st["node"]], st["at"]
        old_left = route["stops"][len(st["done"]):]
        for i, (sid, q) in enumerate(left):
            leg = net.leg(p, node_of[sid], m)
            if leg is None:
                raise bench_error(tid, names.get(sid) or sid, minute)
            path = (st["leg_done"] if i == 0 else []) + leg[2]   # the part driven before the closure stays
            stop = {"station_id": sid, "edge_ids": path}
            if q > 0:
                stop["pickup"] = q
            else:
                stop["drop"] = -q
            stops.append(stop)
            m += leg[1]
            p = node_of[sid]
        routes.append({"truck_id": tid, "stops": stops})
        # reroute log entry: the van's remaining path used a now-closed road, or its order changed
        cut = len(st["leg_done"])
        was = [e for s in old_left for e in s.get("edge_ids", [])][cut:]
        now = [e for s in stops[len(st["done"]):] for e in s["edge_ids"]][cut:]
        hit = sorted(closed.intersection(was))
        reordered = [s[0] for s in left] != [s["station_id"] for s in old_left]
        if hit or reordered:
            log.append({"at_minute": round(st["at"], 3), "truck_id": tid, "node_id": st["node"],
                        "station_id": left[0][0] if left else None,
                        "closed_edge_ids": hit, "old_edge_ids": was, "new_edge_ids": now,
                        "reordered": reordered})
    return {"routes": routes}, log


def bench_error(tid, sid, minute):
    return ValueError(f"{tid} cannot reach {sid} after the closure at minute {minute:g}: "
                      "no open road leads there in time (the closed road may be the only way in)")
