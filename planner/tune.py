"""Tuning bench for planner.bench on a fixed sample of benchmarks_v2 cases.

  python3 -m planner.tune '{"chain": true}' '{"t0": 1.0}'

Each argument is a JSON dict of solve() keyword arguments; '{}' is the current default.
Prints mean km (official evaluator, explicit edge_ids), complete count and mean seconds per difficulty.
"""

import json
from multiprocessing import Pool
from pathlib import Path
import random
import sys
import time

from planner import bench

CASES = Path(__file__).resolve().parent.parent / "benchmarks_v2" / "cases"
SAMPLE = {"easy": 20, "medium": 20, "hard": 30}


def sample():
    rnd = random.Random(2026)
    out = []
    for d, n in SAMPLE.items():
        out += rnd.sample(sorted(CASES.glob(f"{d}_*.json")), n)
    return out


def one(job):
    path, opts = job
    case = bench.B.read_json(path)
    t = time.perf_counter()
    res = bench.solve(case, **opts)["result"]
    return case["difficulty"], res["complete"], res["distance_km"], time.perf_counter() - t


def run(opts, workers=8):
    with Pool(workers) as pool:
        rows = pool.map(one, [(p, opts) for p in sample()], chunksize=1)
    out = {}
    for d in SAMPLE:
        rs = [r for r in rows if r[0] == d]
        out[d] = (sum(r[1] for r in rs), len(rs), sum(r[2] for r in rs) / len(rs), sum(r[3] for r in rs) / len(rs))
    return out


if __name__ == "__main__":
    for arg in sys.argv[1:] or ["{}"]:
        res = run(json.loads(arg))
        print(arg, "  ".join(f"{d}: {km:.3f} km {t:.1f}s ({ok}/{n})" for d, (ok, n, km, t) in res.items()), flush=True)
