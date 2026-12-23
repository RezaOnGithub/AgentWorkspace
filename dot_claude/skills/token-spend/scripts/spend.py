#!/usr/bin/env python3
"""Where the tokens went: cost by category, model and kind of agent, and every cache miss.

Usage: spend.py [days] [projects_dir]     (default: all time, ~/.claude/projects)
Reads every *.jsonl transcript, reconstructs one row per API request, and
attributes API-equivalent cost to: output, uncached input, cache reads,
and cache writes split into cold start / normal growth / rewrite after a miss.
"""
import collections
import datetime as dt
import glob
import json
import os
import sys

# $/MTok: (input, output, cache read, 5m write, 1h write), checked on 2026-12-23 against
# https://platform.claude.com/docs/en/about-claude/pricing. The first key a model's name starts with
# counts, so "claude-opus-5-6" has to come before "claude-opus-5".
RATES = {
    "claude-fable-5-2": (8, 40, 0.20, 10, 16),
    "claude-mythos-5-2": (8, 40, 0.20, 10, 16),
    "claude-fable-5-1": (10, 50, 0.25, 12.5, 20),
    "claude-fable-5": (10, 50, 1.0, 12.5, 20),
    "claude-opus-5-6": (4, 20, 0.20, 5, 8),
    "claude-opus-5-5": (4, 20, 0.20, 5, 8),
    "claude-opus-5": (5, 25, 0.5, 6.25, 10),
    "claude-opus-4-8": (5, 25, 0.5, 6.25, 10),
    "claude-sonnet-5-6": (2, 10, 0.10, 2.5, 4),
    "claude-sonnet-5-5": (2, 10, 0.10, 2.5, 4),
    "claude-sonnet-5": (2, 10, 0.2, 2.5, 4),
    "claude-haiku-5-5": (0.1, 0.5, 0.01, 0.125, 0.2),
    "claude-haiku-4-5": (1, 5, 0.1, 1.25, 2),
}


def rates(model):
    for k, v in RATES.items():
        if model and model.startswith(k):
            return v
    return None


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def arguments():
    """[days] [projects_dir], in either order."""
    days, root = None, os.path.expanduser("~/.claude/projects")
    for a in sys.argv[1:]:
        try:
            days = float(a)
        except ValueError:
            root = a
    if not os.path.isdir(root):
        sys.exit("no such directory: " + root)
    return root, days


def load(root):
    """Return {thread_key: [request rows sorted by time]} and thread metadata."""
    threads = collections.defaultdict(dict)  # thread -> msg_id -> row
    meta = {}
    seen_global = set()
    dup = 0
    for path in glob.glob(os.path.join(root, "**", "*.jsonl"), recursive=True):
        rel = os.path.relpath(path, root)
        is_sub = "/subagents/" in rel
        m = {"sub": is_sub, "type": "main", "fork": False, "path": rel}
        if is_sub:
            mp = path[: -len(".jsonl")] + ".meta.json"
            try:
                j = json.load(open(mp))
                m["type"] = j.get("agentType") or "?"
                m["fork"] = bool(j.get("isFork"))
            except Exception:
                m["type"] = "?"
            m["parent"] = rel.split("/subagents/")[0] + ".jsonl"
        meta[rel] = m
        starts = {}
        rows = threads[rel]
        with open(path, errors="replace") as fh:
            for line in fh:
                if '"usage"' not in line and '"api-request"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                t = d.get("type")
                if t == "api-request":
                    if d.get("id") and d.get("timestamp"):
                        starts[d["id"]] = d["timestamp"]
                    continue
                if t != "assistant":
                    continue
                msg = d.get("message") or {}
                u = msg.get("usage")
                model = msg.get("model")
                mid = msg.get("id")
                if not u or not mid or not model or model.startswith("<"):
                    continue
                when = d.get("timestamp")
                if not when:
                    continue
                cc = u.get("cache_creation") or {}
                w5 = cc.get("ephemeral_5m_input_tokens", 0) or 0
                w1 = cc.get("ephemeral_1h_input_tokens", 0) or 0
                tot_w = u.get("cache_creation_input_tokens", 0) or 0
                if w5 + w1 == 0 and tot_w:
                    w5 = tot_w  # no breakdown: assume 5m
                row = rows.get(mid)
                if row is None:
                    if mid in seen_global:
                        dup += 1
                        continue
                    row = rows[mid] = {"first": when, "ref": d.get("requestRef")}
                # later blocks of the same message carry the final usage
                row.update(
                    model=model,
                    last=when,
                    inp=u.get("input_tokens", 0) or 0,
                    out=u.get("output_tokens", 0) or 0,
                    read=u.get("cache_read_input_tokens", 0) or 0,
                    w5=w5,
                    w1=w1,
                    ttl=d.get("promptCacheRequested"),
                )
                if msg.get("stop_reason"):
                    row["stop"] = msg["stop_reason"]
        for mid, row in rows.items():
            seen_global.add(mid)
            st = starts.get(row.get("ref"))
            row["start"] = ts(st) if st else ts(row["first"])
            row["end"] = ts(row["last"])
            row["prompt"] = row["inp"] + row["read"] + row["w5"] + row["w1"]
    out = {}
    for k, rows in threads.items():
        lst = sorted(rows.values(), key=lambda r: r["start"])
        if lst:
            out[k] = lst
    return out, meta, dup


def main():
    root, days = arguments()
    threads, meta, dup = load(root)
    now = dt.datetime.now(dt.timezone.utc)
    cutoff = now - dt.timedelta(days=days) if days else None

    cat = collections.Counter()  # cost by category
    tok = collections.Counter()
    by_kind = collections.defaultdict(collections.Counter)  # agent kind -> cost cat
    by_model = collections.Counter()
    misses = []
    nreq = 0
    unknown = collections.Counter()
    sub_stats = collections.defaultdict(lambda: collections.Counter())
    fork_rows = []

    for key, rows in threads.items():
        m = meta[key]
        kind = "main" if not m["sub"] else ("fork" if m["fork"] else "sub:" + m["type"])
        prev = None
        for i, r in enumerate(rows):
            if cutoff and r["start"] < cutoff:
                prev = r
                continue
            rt = rates(r["model"])
            if rt is None:
                unknown[r["model"]] += 1
                prev = r
                continue
            nreq += 1
            ri, ro, rr, rw5, rw1 = (x / 1e6 for x in rt)
            write_tok = r["w5"] + r["w1"]
            write_cost = r["w5"] * rw5 + r["w1"] * rw1
            wrate = write_cost / write_tok if write_tok else 0
            c = collections.Counter()
            c["output"] = r["out"] * ro
            c["uncached input"] = r["inp"] * ri
            c["cache read"] = r["read"] * rr
            label = "write: normal growth"
            missed = 0
            if prev is None:
                label = "write: cold start (first request of thread)"
            else:
                gap = (r["start"] - prev["start"]).total_seconds()
                expect = min(prev["prompt"], r["prompt"])
                missed = expect - r["read"]
                if missed > max(3000, 0.1 * expect):
                    ttl = 3600 if (r["w1"] > r["w5"] or r.get("ttl") == "1h") else 300
                    if r["prompt"] < 0.6 * prev["prompt"]:
                        why = "context shrank (compaction/clear)"
                    elif r["model"] != prev["model"]:
                        why = "model switch"
                    elif gap > ttl:
                        why = "TTL expiry (%s)" % ("1h" if ttl == 3600 else "5m")
                    else:
                        why = "prefix changed within TTL"
                    label = "write: rewrite after miss - " + why
                    misses.append(
                        dict(kind=kind, why=why, gap=gap, missed=missed, prompt=r["prompt"],
                             read=r["read"], cost=min(write_tok, missed) * (wrate - rr),
                             when=r["start"], model=r["model"], path=key)
                    )
                else:
                    missed = 0
            if missed:
                mt = min(write_tok, missed)
                c[label] = mt * wrate
                c["write: normal growth"] += (write_tok - mt) * wrate
            else:
                c[label] = write_cost
            cat.update(c)
            by_kind[kind].update(c)
            by_model[r["model"]] += sum(c.values())
            tok["output"] += r["out"]
            tok["uncached input"] += r["inp"]
            tok["cache read"] += r["read"]
            tok["cache write"] += write_tok
            s = sub_stats[kind]
            s["requests"] += 1
            s["prompt_tokens"] += r["prompt"]
            s["cost"] += sum(c.values())
            if i == 0:
                s["threads"] += 1
                s["first_read"] += r["read"]
                s["first_write"] += write_tok
                s["first_prompt"] += r["prompt"]
            prev = r

    total = sum(cat.values())
    if not nreq:
        sys.exit("no priced requests found in " + root + (", unpriced models: %s" % dict(unknown) if unknown else ""))
    span = "last %g days" % days if days else "all time"
    print("=== %s: %d requests, %d threads, API-equivalent $%.0f (dup msgs skipped: %d) ===" % (
        span, nreq, len(threads), total, dup))
    if unknown:
        print("unpriced models skipped:", dict(unknown))
    print("\n-- cost by category --")
    for k, v in cat.most_common():
        print("  %-55s $%9.2f  %5.1f%%" % (k, v, 100 * v / total))
    print("\n-- tokens --")
    for k, v in tok.most_common():
        print("  %-20s %15s" % (k, format(v, ",")))
    hit = tok["cache read"] / max(1, tok["cache read"] + tok["cache write"] + tok["uncached input"])
    print("  input tokens served from cache: %.1f%%" % (100 * hit))
    print("\n-- cost by model --")
    for k, v in by_model.most_common():
        print("  %-22s $%9.2f  %5.1f%%" % (k, v, 100 * v / total))
    print("\n-- by agent kind --")
    print("  %-22s %7s %8s %9s %7s %10s %10s %10s" % (
        "kind", "threads", "requests", "cost$", "share", "avg prompt", "1st read", "1st write"))
    for k, s in sorted(sub_stats.items(), key=lambda kv: -kv[1]["cost"]):
        th = max(1, s["threads"])
        print("  %-22s %7d %8d %9.2f %6.1f%% %10d %10d %10d" % (
            k, s["threads"], s["requests"], s["cost"], 100 * s["cost"] / total,
            s["prompt_tokens"] / max(1, s["requests"]), s["first_read"] / th, s["first_write"] / th))
    print("\n-- cost split inside each kind (read / output / writes) --")
    for k, c in sorted(by_kind.items(), key=lambda kv: -sum(kv[1].values())):
        t = sum(c.values())
        w = sum(v for kk, v in c.items() if kk.startswith("write"))
        mw = sum(v for kk, v in c.items() if "miss" in kk)
        print("  %-22s read %5.1f%%  output %5.1f%%  writes %5.1f%% (of which miss rewrites %5.1f%%)" % (
            k, 100 * c["cache read"] / t, 100 * c["output"] / t, 100 * w / t, 100 * mw / t))

    print("\n-- miss events: %d, avoidable cost (write premium over a read) $%.2f = %.1f%% of total --" % (
        len(misses), sum(x["cost"] for x in misses), 100 * sum(x["cost"] for x in misses) / total))
    agg = collections.defaultdict(lambda: [0, 0.0, 0])
    for x in misses:
        a = agg[("main" if x["kind"] == "main" else "subagent/fork", x["why"])]
        a[0] += 1
        a[1] += x["cost"]
        a[2] += x["missed"]
    for k, a in sorted(agg.items(), key=lambda kv: -kv[1][1]):
        print("  %-14s %-36s n=%4d  $%8.2f  tokens rewritten %s" % (k[0], k[1], a[0], a[1], format(a[2], ",")))
    print("\n-- 12 most expensive misses --")
    for x in sorted(misses, key=lambda x: -x["cost"])[:12]:
        print("  %s %-10s %-34s gap %6.0fs  rewrote %8s of %8s  $%6.2f  %s" % (
            x["when"].strftime("%m-%d %H:%M"), x["kind"][:10], x["why"], x["gap"],
            format(int(x["missed"]), ","), format(x["prompt"], ","), x["cost"], x["model"]))

    # Parent misses that coincide with waiting on children: main-thread TTL expiries
    main_ttl = [x for x in misses if x["kind"] == "main" and x["why"].startswith("TTL")]
    print("\n-- main-thread TTL expiries (the 'parent went cold while waiting' case): n=%d, $%.2f --" % (
        len(main_ttl), sum(x["cost"] for x in main_ttl)))
    gaps = sorted(x["gap"] / 60 for x in main_ttl)
    if gaps:
        print("  gap minutes: min %.0f  median %.0f  max %.0f" % (gaps[0], gaps[len(gaps) // 2], gaps[-1]))


if __name__ == "__main__":
    main()
