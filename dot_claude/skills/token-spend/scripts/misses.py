#!/usr/bin/env python3
"""Why the cache was missed, what forks cost, and how large contexts got.

Usage: misses.py [projects_dir]     (always all time)
"""
import bisect, collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I leaves it out
sys.dont_write_bytecode = True
import spend
threads, meta, dup = spend.load(spend.arguments()[0])
M = 1e6
kind = lambda k: "main" if not meta[k]["sub"] else ("fork" if meta[k]["fork"] else meta[k]["type"])
children = collections.defaultdict(list)
for k in threads:
    if meta[k]["sub"]:
        children[meta[k]["parent"]].append(k)

def is_miss(prev, r):
    expect = min(prev["prompt"], r["prompt"]); missed = expect - r["read"]
    return missed if missed > max(3000, 0.1 * expect) else 0

# 1. main-thread 1h expiries: were children running during the gap?
print("== main-thread TTL expiries: what was happening in the gap ==")
agg = collections.defaultdict(lambda: [0, 0.0, []])
for k, rows in threads.items():
    if meta[k]["sub"]: continue
    kid_times = sorted(r["start"] for c in children.get(k, []) for r in threads[c])
    for prev, r in zip(rows, rows[1:]):
        missed = is_miss(prev, r)
        gap = (r["start"] - prev["start"]).total_seconds()
        if not missed or gap <= 3600 or r["prompt"] < 0.6 * prev["prompt"]: continue
        rt = spend.rates(r["model"])
        if not rt: continue
        w = r["w5"] + r["w1"]; cost = min(w, missed) * ((r["w5"]*rt[3] + r["w1"]*rt[4]) / max(1, w) - rt[2]) / M
        lo = bisect.bisect_right(kid_times, prev["end"]); hi = bisect.bisect_left(kid_times, r["start"])
        if hi > lo:
            idle_tail = (r["start"] - kid_times[hi-1]).total_seconds()
            lab = "children active, parent resumed <10 min after last child request" if idle_tail < 600 else "children active earlier in gap, then >10 min quiet (user away)"
        else:
            lab = "no child activity (user away / idle session)"
        a = agg[lab]; a[0] += 1; a[1] += cost; a[2].append(gap / 60)
for lab, a in sorted(agg.items(), key=lambda kv: -kv[1][1]):
    g = sorted(a[2]); print("  %-66s n=%3d $%7.2f  gap min median %.0f max %.0f" % (lab, a[0], a[1], g[len(g)//2], g[-1]))

# 2. subagent 5m expiries: preceding stop reason and gap
print("\n== subagent 5m-TTL expiries: state before the gap ==")
agg = collections.defaultdict(lambda: [0, 0.0, []])
for k, rows in threads.items():
    if not meta[k]["sub"]: continue
    for prev, r in zip(rows, rows[1:]):
        missed = is_miss(prev, r); gap = (r["start"] - prev["start"]).total_seconds()
        if not missed or gap <= 300 or r["w1"] > r["w5"] or r["prompt"] < 0.6 * prev["prompt"]: continue
        rt = spend.rates(r["model"]); w = r["w5"] + r["w1"]
        cost = min(w, missed) * (rt[3] - rt[2]) / M
        a = agg[(kind(k), prev.get("stop"))]; a[0] += 1; a[1] += cost; a[2].append(gap / 60)
for lab, a in sorted(agg.items(), key=lambda kv: -kv[1][1]):
    g = sorted(a[2]); print("  %-10s after %-10s n=%3d $%7.2f  gap min median %.0f  p90 %.0f" % (lab[0], lab[1], a[0], a[1], g[len(g)//2], g[int(len(g)*.9)]))

# 3. TTL actually used per kind
print("\n== cache-write TTL by kind (tokens) ==")
t = collections.defaultdict(collections.Counter)
for k, rows in threads.items():
    for r in rows: t[kind(k)]["5m"] += r["w5"]; t[kind(k)]["1h"] += r["w1"]
for kd, c in t.items(): print("  %-16s 5m %12s  1h %12s" % (kd, format(c["5m"], ","), format(c["1h"], ",")))

# 4. forks: first request
print("\n== forks: first request (does the fork read the parent's prefix?) ==")
for k, rows in threads.items():
    if kind(k) != "fork": continue
    r = rows[0]; p = threads.get(meta[k]["parent"], [])
    pp = [x for x in p if x["start"] <= r["start"]]
    print("  parent ctx at spawn %8s | fork 1st prompt %8s read %8s write %8s | %3d requests, model %s" % (
        format(pp[-1]["prompt"], ",") if pp else "?", format(r["prompt"], ","), format(r["read"], ","), format(r["w5"] + r["w1"], ","), len(rows), r["model"]))

# 5. cost by prompt-size bucket
print("\n== where cache-read dollars are spent, by context size of the request ==")
b = collections.defaultdict(lambda: [0, 0.0, 0.0])
edges = [50, 100, 200, 400, 600, 1000]
for k, rows in threads.items():
    for r in rows:
        rt = spend.rates(r["model"])
        if not rt: continue
        e = next(x for x in edges if r["prompt"] <= x * 1000 or x == 1000)
        g = "main" if kind(k) == "main" else "subagents"
        a = b[(g, e)]; a[0] += 1; a[1] += r["read"] * rt[2] / M; a[2] += r["out"] * rt[1] / M
for (g, e), a in sorted(b.items()):
    print("  %-10s ctx <=%4dK  requests %6d  read $%8.2f  output $%8.2f" % (g, e, a[0], a[1], a[2]))

# 6. thread length
print("\n== requests per thread / peak context ==")
for kd in ["main", "worker", "reviewer", "general-purpose", "researcher", "scout", "fork"]:
    L = sorted(len(rows) for k, rows in threads.items() if kind(k) == kd)
    P = sorted(max(r["prompt"] for r in rows) for k, rows in threads.items() if kind(k) == kd)
    if L: print("  %-16s threads %3d  requests median %4d p90 %4d max %5d | peak ctx median %7s p90 %7s max %7s" % (
        kd, len(L), L[len(L)//2], L[int(len(L)*.9)], L[-1], format(P[len(P)//2], ","), format(P[int(len(P)*.9)], ","), format(P[-1], ",")))

# 7. counterfactual: every non-fork subagent had been a fork of its parent
print("\n== counterfactual: each fresh subagent run as a fork instead ==")
tot = collections.Counter(); over = 0; n = 0
for k, rows in threads.items():
    if not meta[k]["sub"] or meta[k]["fork"]: continue
    p = threads.get(meta[k]["parent"], [])
    pp = [x for x in p if x["start"] <= rows[0]["start"]]
    if not pp: continue
    P = pp[-1]["prompt"]; prt = spend.rates(pp[-1]["model"]); n += 1
    if max(r["prompt"] for r in rows) + P > 1_000_000: over += 1
    for r in rows:
        rt = spend.rates(r["model"])
        if not rt or not prt: continue
        actual = (r["inp"]*rt[0] + r["out"]*rt[1] + r["read"]*rt[2] + r["w5"]*rt[3] + r["w1"]*rt[4]) / M
        tot["actual"] += actual
        tot["extra reads of parent prefix"] += P * prt[2] / M
        # same tokens repriced at the parent's model (forks inherit the model), keeping each write's TTL
        tot["same tokens at parent-model prices"] += (r["inp"]*prt[0] + r["out"]*prt[1] + r["read"]*prt[2] + r["w5"]*prt[3] + r["w1"]*prt[4]) / M
    r0 = rows[0]; rt = spend.rates(r0["model"])
    if rt: tot["cold-start writes saved (upper bound)"] += (r0["w5"]*rt[3] + r0["w1"]*rt[4]) / M
print("  subagent threads matched to a parent: %d; would exceed 1M context as a fork: %d" % (n, over))
for kk, v in tot.items(): print("  %-42s $%9.2f" % (kk, v))
