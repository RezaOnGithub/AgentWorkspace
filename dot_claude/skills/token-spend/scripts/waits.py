#!/usr/bin/env python3
"""Which tool calls a worker was waiting on when its 5-minute cache expired.

Usage: waits.py [projects_dir]     (always all time)
"""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I leaves it out
sys.dont_write_bytecode = True
import spend
root = spend.arguments()[0]
threads, meta, _ = spend.load(root)
want = {}  # path -> {last-block timestamp of prev request: (gap, cost)}
for k, rows in threads.items():
    if not meta[k]["sub"] or meta[k]["type"] != "worker": continue
    for prev, r in zip(rows, rows[1:]):
        expect = min(prev["prompt"], r["prompt"]); missed = expect - r["read"]
        gap = (r["start"] - prev["start"]).total_seconds()
        if missed > max(3000, 0.1 * expect) and gap > 300 and prev.get("stop") == "tool_use":
            want.setdefault(k, {})[prev["last"]] = (gap, min(r["w5"], missed) * 4.8 / 1e6)
agg = collections.defaultdict(lambda: [0, 0.0, []]); ex = collections.defaultdict(list)
for k, w in want.items():
    by_ts = collections.defaultdict(list)
    for line in open(os.path.join(root, k), errors="replace"):
        if '"tool_use"' not in line: continue
        try: d = json.loads(line)
        except Exception: continue
        if d.get("type") != "assistant" or d.get("timestamp") not in w: continue
        for b in d["message"].get("content", []):
            if b.get("type") == "tool_use":
                by_ts[d["timestamp"]].append(b)
    for t, (gap, cost) in w.items():
        names = sorted({b["name"] for b in by_ts.get(t, [])}) or ["?"]
        key = "+".join(names)
        a = agg[key]; a[0] += 1; a[1] += cost; a[2].append(gap / 60)
        for b in by_ts.get(t, []):
            i = b.get("input", {})
            ex[key].append((round(gap / 60), (i.get("command") or i.get("description") or i.get("subagent_type") or str(i))[:110].replace("\n", " "), i.get("run_in_background"), i.get("timeout")))
for key, a in sorted(agg.items(), key=lambda kv: -kv[1][1]):
    g = sorted(a[2]); print("%-28s n=%3d $%7.2f gap min median %.0f max %.0f" % (key, a[0], a[1], g[len(g)//2], g[-1]))
    for e in sorted(ex[key], reverse=True)[:6]: print("     %4d min | bg=%s timeout=%s | %s" % (e[0], e[2], e[3], e[1]))
