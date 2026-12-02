"""Tests for planner/live.py: re-planning after a road closes while the vans drive.

    python3 -m pytest planner/test_live.py -q
"""
import json
import random
from pathlib import Path

import pytest

from planner import bench, live

B = bench.B
ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "benchmarks_v2" / "cases"


def load(cid):
    case = B.read_json(CASES / f"{cid}.json")
    return case, bench.solve(case, seed=1, iters=3000, restarts=1)["solution"]


def both_ways(case, e):
    a, b = e.split("_")
    ids = {x["id"] for x in case["edges"]}
    return [e] + ([f"{b}_{a}"] if f"{b}_{a}" in ids else [])


def on_path_closure(case, sol, rnd):
    """A road some van enters later in its plan, and a minute before it gets there."""
    res = B.evaluate(case, sol)
    route = rnd.choice([r for r in res["routes"] if len(r["traversals"]) > 3])
    t = route["traversals"]
    x = t[rnd.randrange(len(t) // 2, len(t))]
    return x["depart_minute"] * 0.6 + 0.5, both_ways(case, x["edge_id"])


def check(case, sol, minute, ids):
    out = live.replan(case, sol, minute, ids)
    res = out["result"]
    assert res["complete"]
    assert out["case"]["events"][-1]["edge_ids"] == list(dict.fromkeys(ids))
    # no van enters a closed road after it closes
    for r in res["routes"]:
        for x in r["traversals"]:
            assert not (x["edge_id"] in ids and x["depart_minute"] >= minute - 1e-6)
    # what was done before the closure stays as it was
    old = {r["truck_id"]: r for r in B.evaluate(case, sol)["routes"]}
    for r in res["routes"]:
        before = [v for v in old[r["truck_id"]]["visits"] if v["at_minute"] <= minute]
        assert [(v["station_id"], v["at_minute"]) for v in r["visits"][:len(before)]] == \
               [(v["station_id"], v["at_minute"]) for v in before]
    return out


@pytest.mark.parametrize("cid", ["hard_evening_s72", "hard_daytime_s71", "medium_night_s76"])
def test_closure_on_a_van_path(cid):
    case, sol = load(cid)
    rnd = random.Random(cid)
    for _ in range(3):
        minute, ids = on_path_closure(case, sol, rnd)
        out = check(case, sol, minute, ids)
        assert out["reroutes"]["reroutes"], "a van that would use the closed road must be rerouted"
        for e in out["reroutes"]["reroutes"]:
            assert not set(ids).intersection(e["new_edge_ids"])


def test_control_cases():
    for p in sorted(CASES.glob("edge_*.json")):
        case, sol = load(p.stem)
        res = B.evaluate(case, sol)
        if res["makespan_minutes"] < 2:
            continue
        rnd = random.Random(p.stem)
        route = max(res["routes"], key=lambda r: len(r["traversals"]))
        if not route["traversals"]:
            continue
        x = route["traversals"][-1]
        try:
            check(case, sol, max(0.5, x["depart_minute"] / 2), both_ways(case, x["edge_id"]))
        except ValueError as e:      # a closure may cut a station off: say so, never return a broken plan
            assert "cannot reach" in str(e)


def test_closure_off_every_path_changes_nothing_but_the_order():
    case, sol = load("hard_evening_s72")
    res = B.evaluate(case, sol)
    used = {x["edge_id"] for r in res["routes"] for x in r["traversals"]}
    free = next(e["id"] for e in case["edges"] if e["id"] not in used)
    out = check(case, sol, 5.0, [free])
    assert out["after"]["distance_km"] <= out["before"]["distance_km"] + 1e-6
    assert all(not e["closed_edge_ids"] for e in out["reroutes"]["reroutes"])


def test_bad_requests():
    case, sol = load("hard_evening_s72")
    with pytest.raises(ValueError):
        live.replan(case, sol, 5.0, ["no_such_road"])
    with pytest.raises(ValueError):
        live.replan(case, sol, 5.0, [])
    with pytest.raises(ValueError):
        live.replan(case, sol, 10_000.0, [case["edges"][0]["id"]])
