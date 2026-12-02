"""Solver for benchmarks_v2 cases.

Pipeline:
  1. Start from the official greedy baseline (always complete on the published set).
  2. Simulated annealing over per-van stop sequences with signed quantities
     (+pickup / -drop). Moves: relocate/swap/reverse inside a route, move or
     exchange zero-net segments between vans, shift quantity between visits of
     one station, split a visit, move a pickup->drop pair to another van.
     Cost = total km on the final (all closures applied) road graph, which is an
     upper bound on the real km, + tiny makespan weight + deadline penalty.
  3. Emit legs with explicit ``edge_ids``: shortest-km path that only enters a
     road before its closure minute (exact label-setting on (km, minutes)).
  4. Replay with the official ``benchmarks_v2/benchmark.py`` evaluator and keep
     the better of ours and greedy, so the result is never worse than greedy.

CLI:
  python -m planner.bench solve CASE.json [-o solution.json]
  python -m planner.bench run [--cases DIR] [--workers 8] [--out results.csv]
  python -m planner.bench summary [results.csv]
"""

import argparse
import csv
from heapq import heappop, heappush
import json
import math
from multiprocessing import Pool
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmarks_v2"))
import benchmark as B  # noqa: E402  official evaluator and greedy

EPS = 1e-9
BIG = 1e6
CAP = 10
W_MAKESPAN = 1e-4      # km per minute: makespan only breaks ties
W_LATE = 100.0         # km per minute past the deadline
ITERS = {"easy": 30000, "medium": 150000, "hard": 400000}
RESTARTS = 4           # independent anneals, best one is kept


class Net:
    """Road graph with closure minutes per edge."""

    def __init__(self, case):
        self.period = case["period"]
        self.deadline = case["deadline_minutes"]
        self.ids = [n["id"] for n in case["nodes"]]
        ix = self.ix = {k: i for i, k in enumerate(self.ids)}
        close = {}
        for ev in case["events"]:
            for e in ev["edge_ids"]:
                close[e] = min(close.get(e, math.inf), ev["at_minute"])
        self.last_close = max(close.values(), default=-math.inf)
        self.out = [[] for _ in self.ids]
        for e in case["edges"]:
            self.out[ix[e["from"]]].append(
                (ix[e["to"]], e["distance_km"], e["travel_minutes"][self.period], e["id"],
                 close.get(e["id"], math.inf)))
        n = len(self.ids)
        self.D = [[BIG] * n for _ in range(n)]
        self.T = [[BIG] * n for _ in range(n)]
        self.prev = [None] * n
        for s in range(n):
            self._static(s)

    def _static(self, s):
        """Shortest (km, minutes) tree on the final graph, where every closure has happened."""
        best = {s: (0.0, 0.0)}
        par = {}
        q = [(0.0, 0.0, s)]
        while q:
            k, m, u = heappop(q)
            if best.get(u) != (k, m):
                continue
            self.D[s][u], self.T[s][u] = k, m
            for v, ek, em, eid, cl in self.out[u]:
                if cl < math.inf:
                    continue
                c = (k + ek, m + em)
                if c < best.get(v, (math.inf, math.inf)):
                    best[v] = c
                    par[v] = (u, eid, ek, em)
                    heappush(q, (*c, v))
        self.prev[s] = par

    def leg(self, s, t, m0):
        """Shortest-km path s->t departing at minute m0; a road is usable only if
        entered strictly before its closure. Returns (km, minutes, edge_ids) or None."""
        if s == t:
            return 0.0, 0.0, []
        if m0 > self.last_close + EPS and self.D[s][t] < BIG:
            edges, u = [], t
            par = self.prev[s]
            while u != s:
                u, eid, _, _ = par[u]
                edges.append(eid)
            return self.D[s][t], self.T[s][t], edges[::-1]
        # Label-setting on km; keep (km, arrival) labels that are not dominated.
        labels = []  # (node, km, minute, parent_label, edge_id)
        front = {s: [(0.0, m0)]}
        q = [(0.0, m0, 0)]
        labels.append((s, 0.0, m0, -1, None))
        while q:
            k, m, li = heappop(q)
            u = labels[li][0]
            if u == t:
                edges = []
                while labels[li][3] >= 0:
                    edges.append(labels[li][4])
                    li = labels[li][3]
                return k, m - m0, edges[::-1]
            for v, ek, em, eid, cl in self.out[u]:
                if cl <= m + EPS:
                    continue
                nk, nm = k + ek, m + em
                if nm > self.deadline + EPS:
                    continue
                fr = front.setdefault(v, [])
                if any(a <= nk + EPS and b <= nm + EPS for a, b in fr):
                    continue
                fr.append((nk, nm))
                labels.append((v, nk, nm, li, eid))
                heappush(q, (nk, nm, len(labels) - 1))
        return None


class Problem:
    def __init__(self, case):
        self.case = case
        self.net = Net(case)
        self.sids = [s["id"] for s in case["stations"]]
        self.six = {k: i for i, k in enumerate(self.sids)}
        self.snode = [self.net.ix[s["node_id"]] for s in case["stations"]]
        self.trucks = sorted(case["trucks"], key=lambda t: t["id"])
        self.start = [self.net.ix[t["start_node_id"]] for t in self.trucks]

    # ---- conversion --------------------------------------------------------
    def from_solution(self, sol):
        by = {r["truck_id"]: r["stops"] for r in sol["routes"]}
        routes = []
        for t in self.trucks:
            r = [[self.six[s["station_id"]], s.get("pickup", 0) - s.get("drop", 0)]
                 for s in by.get(t["id"], [])]
            routes.append(normalize(r))
        return routes

    def to_solution(self, routes, with_edges=True):
        out = []
        for ti, r in enumerate(routes):
            if not r:
                continue
            stops, p, m = [], self.start[ti], 0.0
            for si, q in r:
                stop = {"station_id": self.sids[si]}
                if q > 0:
                    stop["pickup"] = q
                else:
                    stop["drop"] = -q
                if with_edges:
                    leg = self.net.leg(p, self.snode[si], m)
                    if leg is None:
                        raise ValueError("no open path for a leg")
                    m += leg[1]
                    stop["edge_ids"] = leg[2]
                p = self.snode[si]
                stops.append(stop)
            out.append({"truck_id": self.trucks[ti]["id"], "stops": stops})
        return {"routes": out}

    # ---- cost on the static matrices --------------------------------------
    def rcost(self, ti, r):
        D, T, sn = self.net.D, self.net.T, self.snode
        p, k, m = self.start[ti], 0.0, 0.0
        for si, _ in r:
            n = sn[si]
            k += D[p][n]
            m += T[p][n]
            p = n
        return k, m

    def total(self, costs):
        km = sum(c[0] for c in costs)
        ms = max(c[1] for c in costs)
        return km + W_MAKESPAN * ms + W_LATE * max(0.0, ms - self.net.deadline)


def normalize(r):
    out = []
    for si, q in r:
        if q == 0:
            continue
        if out and out[-1][0] == si:
            out[-1][1] += q
            if out[-1][1] == 0:
                out.pop()
        else:
            out.append([si, q])
    return out


def feasible(r):
    load = 0
    for _, q in r:
        load += q
        if load < 0 or load > CAP:
            return False
    return load == 0


def zero_ends(r, i):
    s, ends = 0, []
    for j in range(i, len(r)):
        s += r[j][1]
        if s == 0:
            ends.append(j)
    return ends


def anneal(pb, routes, iters, seed):
    rnd = random.Random(seed)
    nt = len(routes)
    routes = [[list(s) for s in r] for r in routes]
    costs = [pb.rcost(i, r) for i, r in enumerate(routes)]
    cur = pb.total(costs)
    best, best_routes = cur, [[list(s) for s in r] for r in routes]
    t0, t1 = 0.4, 0.002

    def cp(r):
        return [list(s) for s in r]

    def move():
        kind = rnd.random()
        a = rnd.randrange(nt)
        ra = routes[a]
        if kind < 0.15:                                   # relocate inside route
            if len(ra) < 2:
                return None
            r = cp(ra)
            s = r.pop(rnd.randrange(len(r)))
            r.insert(rnd.randrange(len(r) + 1), s)
            return {a: r}
        if kind < 0.25:                                   # swap inside route
            if len(ra) < 2:
                return None
            r = cp(ra)
            i, j = rnd.sample(range(len(r)), 2)
            r[i], r[j] = r[j], r[i]
            return {a: r}
        if kind < 0.35:                                   # reverse a segment
            if len(ra) < 3:
                return None
            i, j = sorted(rnd.sample(range(len(ra)), 2))
            r = cp(ra)
            r[i:j + 1] = r[i:j + 1][::-1]
            return {a: r}
        if kind < 0.55:                                   # move a zero-net segment
            if not ra:
                return None
            i = rnd.randrange(len(ra))
            ends = zero_ends(ra, i)
            if not ends:
                return None
            j = rnd.choice(ends)
            seg = cp(ra[i:j + 1])
            r = cp(ra[:i] + ra[j + 1:])
            b = rnd.randrange(nt)
            if b == a:
                p = rnd.randrange(len(r) + 1)
                return {a: r[:p] + seg + r[p:]}
            rb = cp(routes[b])
            p = rnd.randrange(len(rb) + 1)
            return {a: r, b: rb[:p] + seg + rb[p:]}
        if kind < 0.65:                                   # exchange zero-net segments
            b = rnd.randrange(nt)
            rb = routes[b]
            if b == a or not ra or not rb:
                return None
            i, k = rnd.randrange(len(ra)), rnd.randrange(len(rb))
            ea, eb = zero_ends(ra, i), zero_ends(rb, k)
            if not ea or not eb:
                return None
            j, l = rnd.choice(ea), rnd.choice(eb)
            return {a: cp(ra[:i] + rb[k:l + 1] + ra[j + 1:]),
                    b: cp(rb[:k] + ra[i:j + 1] + rb[l + 1:])}
        if kind < 0.78:                                   # shift units between visits of a station
            if not ra:
                return None
            i = rnd.randrange(len(ra))
            si, q = ra[i]
            others = [(b, j) for b in range(nt) for j, s in enumerate(routes[b])
                      if s[0] == si and (b, j) != (a, i)]
            if not others:
                return None
            b, j = rnd.choice(others)
            k = rnd.randint(1, abs(q))
            sg = 1 if q > 0 else -1
            ch = {a: cp(ra)}
            if b != a:
                ch[b] = cp(routes[b])
            ch[a][i][1] -= sg * k
            ch[b][j][1] += sg * k
            return ch
        if kind < 0.86:                                   # split a visit inside route
            if not ra:
                return None
            i = rnd.randrange(len(ra))
            si, q = ra[i]
            if abs(q) < 2:
                return None
            k = rnd.randint(1, abs(q) - 1)
            sg = 1 if q > 0 else -1
            r = cp(ra)
            r[i][1] -= sg * k
            r.insert(rnd.randrange(len(r) + 1), [si, sg * k])
            return {a: r}
        # move part of a pickup->drop pair to another van
        if len(ra) < 2:
            return None
        picks = [i for i, s in enumerate(ra) if s[1] > 0]
        if not picks:
            return None
        i = rnd.choice(picks)
        drops = [j for j in range(i + 1, len(ra)) if ra[j][1] < 0]
        if not drops:
            return None
        j = rnd.choice(drops)
        k = rnd.randint(1, min(ra[i][1], -ra[j][1]))
        b = rnd.randrange(nt)
        r = cp(ra)
        r[i][1] -= k
        r[j][1] += k
        rb = r if b == a else cp(routes[b])
        p1 = rnd.randrange(len(rb) + 1)
        rb.insert(p1, [ra[i][0], k])
        p2 = rnd.randrange(p1 + 1, len(rb) + 1)
        rb.insert(p2, [ra[j][0], -k])
        return {a: r} if b == a else {a: r, b: rb}

    for it in range(iters):
        ch = move()
        if not ch:
            continue
        ok = True
        for b in ch:
            ch[b] = normalize(ch[b])
            if not feasible(ch[b]):
                ok = False
                break
        if not ok:
            continue
        nc = list(costs)
        for b, r in ch.items():
            nc[b] = pb.rcost(b, r)
        new = pb.total(nc)
        d = new - cur
        temp = t0 * (t1 / t0) ** (it / iters)
        if d <= 1e-12 or rnd.random() < math.exp(-d / temp):
            for b, r in ch.items():
                routes[b] = r
            costs, cur = nc, new
            if cur < best - 1e-9:
                best, best_routes = cur, [[list(s) for s in r] for r in routes]
    return best_routes


def with_edges_from_eval(sol, result):
    """Attach the evaluator's own traversed edges to a path-free solution."""
    by = {r["truck_id"]: r for r in result["routes"]}
    out = []
    for route in sol["routes"]:
        rep = by[route["truck_id"]]
        stops, prev = [], 0
        for stop, visit in zip(route["stops"], rep["visits"]):
            cur = visit["edges_traversed"]
            stops.append({**stop, "edge_ids": rep["edge_ids"][prev:cur]})
            prev = cur
        out.append({"truck_id": route["truck_id"], "stops": stops})
    return {"routes": out}


def strip_edges(sol):
    return {"routes": [{"truck_id": r["truck_id"],
                        "stops": [{k: v for k, v in s.items() if k != "edge_ids"} for s in r["stops"]]}
                       for r in sol["routes"]]}


def score(res):
    return (not res["complete"], round(res["distance_km"], 9), res["makespan_minutes"])


def solve(case, iters=None, seed=None):
    """Return dict with best solution (explicit edge_ids), its metrics, and the greedy baseline."""
    t_start = time.perf_counter()
    pb = Problem(case)
    g = B.greedy(case)
    g_res = B.evaluate(case, g)
    g_edges = with_edges_from_eval(g, g_res)
    iters = iters or ITERS.get(case.get("difficulty"), 20000)
    seed = case.get("seed", 0) if seed is None else seed
    start = pb.from_solution(g)
    method, sol, res = "greedy", g_edges, B.evaluate(case, g_edges)
    for k in range(RESTARTS):
        routes = anneal(pb, start, iters, seed * 101 + k)
        try:
            ours = pb.to_solution(routes, with_edges=True)
            o_res = B.evaluate(case, ours)
        except ValueError:
            continue
        if score(o_res) < score(res):
            method, sol, res = "anneal", ours, o_res
    return {"method": method, "solution": sol, "result": res, "greedy": g, "greedy_result": g_res,
            "runtime_ms": (time.perf_counter() - t_start) * 1000}


# ---- CLI -------------------------------------------------------------------
FIELDS = ["case_id", "difficulty", "period", "table", "method", "complete", "unmet_target",
          "distance_km", "makespan_minutes", "reroute_count", "runtime_ms", "error"]


def _row(case, table, method, res, ms=0.0, err=""):
    row = {"case_id": case["id"], "difficulty": case.get("difficulty", "edge"),
           "period": case["period"], "table": table, "method": method, "runtime_ms": round(ms, 1),
           "error": err}
    if res:
        row.update({k: res[k] for k in ("complete", "unmet_target", "distance_km",
                                         "makespan_minutes", "reroute_count")})
    return row


def run_one(path):
    case = B.read_json(path)
    rows = []
    try:
        out = solve(case)
        rows.append(_row(case, "edge_ids", "greedy", B.evaluate(case, with_edges_from_eval(
            out["greedy"], out["greedy_result"]))))
        rows.append(_row(case, "edge_ids", "ours", out["result"], out["runtime_ms"]))
        rows.append(_row(case, "evaluator_router", "greedy", out["greedy_result"]))
        rows.append(_row(case, "evaluator_router", "ours",
                         B.evaluate(case, strip_edges(out["solution"]))))
        return rows, out["solution"]
    except Exception as e:  # noqa: BLE001 - report every failure in the table
        return [_row(case, "edge_ids", "ours", None, err=f"{type(e).__name__}: {e}")], None


def summary(path):
    """Print both tables from a run CSV: mean km / makespan per difficulty, ours vs greedy."""
    rows = list(csv.DictReader(Path(path).open(encoding="utf-8")))
    titles = {"edge_ids": "Таблица 1 — полные решения (явные edge_ids)",
              "evaluator_router": "Таблица 2 — только планы остановок (маршрутизатор оценщика)"}
    lines = []
    for table, title in titles.items():
        lines += [f"\n{title}", "| сложность | метод | complete | ср. км | ср. makespan, мин | ошибки |",
                  "|---|---|---|---|---|---|"]
        for diff in ("easy", "medium", "hard", "edge"):
            for method in ("greedy", "ours"):
                rs = [r for r in rows if r["table"] == table and r["difficulty"] == diff and r["method"] == method]
                if not rs:
                    continue
                ok = [r for r in rs if r["complete"] == "True"]
                km = sum(float(r["distance_km"]) for r in ok) / max(1, len(ok))
                ms = sum(float(r["makespan_minutes"]) for r in ok) / max(1, len(ok))
                err = sum(bool(r["error"]) for r in rs)
                lines.append(f"| {diff} | {method} | {len(ok)}/{len(rs)} | {km:.2f} | {ms:.1f} | {err} |")
    ours = {r["case_id"]: float(r["distance_km"]) for r in rows
            if r["table"] == "edge_ids" and r["method"] == "ours" and r["complete"] == "True"}
    base = {r["case_id"]: float(r["distance_km"]) for r in rows
            if r["table"] == "edge_ids" and r["method"] == "greedy" and r["complete"] == "True"}
    common = [c for c in ours if c in base]
    better = sum(ours[c] < base[c] - 1e-9 for c in common)
    worse = sum(ours[c] > base[c] + 1e-9 for c in common)
    lines.append(f"\nПо сценариям (edge_ids): короче greedy {better}, равно {len(common) - better - worse}, "
                 f"длиннее {worse} из {len(common)}")
    text = "\n".join(lines)
    print(text)
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("solve")
    s.add_argument("case", type=Path)
    s.add_argument("-o", "--output", type=Path)
    s.add_argument("--iters", type=int)
    r = sub.add_parser("run")
    r.add_argument("--cases", type=Path, default=ROOT / "benchmarks_v2" / "cases")
    r.add_argument("--out", type=Path, default=ROOT / "results" / "ours.csv")
    r.add_argument("--solutions", type=Path)
    r.add_argument("--workers", type=int, default=8)
    r.add_argument("--limit", type=int)
    sm = sub.add_parser("summary")
    sm.add_argument("csv", type=Path, nargs="?", default=ROOT / "results" / "ours.csv")
    a = ap.parse_args()
    if a.cmd == "summary":
        summary(a.csv)
        return 0
    if a.cmd == "solve":
        case = B.read_json(a.case)
        out = solve(case, iters=a.iters)
        res, g = out["result"], out["greedy_result"]
        print(f"{case['id']}: {out['method']}  {res['distance_km']:.2f} km / {res['makespan_minutes']:.1f} min"
              f"  (greedy {g['distance_km']:.2f} km / {g['makespan_minutes']:.1f} min)  complete={res['complete']}"
              f"  {out['runtime_ms']:.0f} ms")
        if a.output:
            B.write_json(a.output, out["solution"])
        return 0
    paths = sorted(p for p in a.cases.glob("*.json") if not p.name.endswith(".spec.json"))[: a.limit]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    errors = 0
    with Pool(a.workers) as pool, a.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for n, (rows, sol) in enumerate(pool.imap_unordered(run_one, paths, chunksize=2), 1):
            w.writerows(rows)
            errors += any(r["error"] for r in rows)
            if sol and a.solutions:
                B.write_json(a.solutions / f"{rows[0]['case_id']}.json", sol)
            if n % 50 == 0:
                print(f"{n}/{len(paths)}", flush=True)
    print(f"{len(paths)} cases, {errors} errors -> {a.out}")
    summary(a.out)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
