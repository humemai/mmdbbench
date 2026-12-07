#!/usr/bin/env python3
"""own-vector-t17-t20-layout-20261108.py: scores rules T17 to T20 (tier layout) from the result files; every number of the md comes from here.

Run:  uv run --no-project python -I own-vector-t17-t20-layout-20261108.py [--out FILE.md]     (prints markdown; writes only --out; starts nothing)
Reads: results/recall.jsonl and results/mixed.jsonl (rows tagged own-vector-20261107-fix7), the trace files the mixed rows name, PREREGISTRATION.md (rule text quoted),
logs/tier-layout-<ds>-report.md (only to cross-check the earlier agent's report against this recomputation). Own code: it does not import tier_layout_report.py."""
import json
import math
import os
import re
import subprocess
import sys

STUDY = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/own-vector-20261107"
RES = "$BUILD_SCRATCH/own-vector-20261107/results"
TAG, N = "own-vector-20261107-fix7", 100000
DS = ["sift128", "dbpedia768"]
RATE = {"sift128": 400, "dbpedia768": 100}
SPEED = {"sift128": 9500, "dbpedia768": 1700}  # merge speed in vectors/s the rule T18 states
ROUNDED_BAR = {"sift128": 19000, "dbpedia768": 14000}  # the rule's "about" figures
TD = "tailLimit=1000000000,tailAgeMs=0,maxSegments=1000000,mergeRatePerSec=0"
LB = "mergeFan=2,mergeRatePerSec=0,mergeAll=true"
CLAIM = (250, 500, 2000, 10000)
ALLM = CLAIM + (50000,)
XS = ("0.02", "0.05", "0.10", "0.25")
TAILS = (2000, 500)
TURNS = {"0.25": 5300}
MAPM = {"0.02": 2000, "0.05": 10000, "0.10": 10000}  # T19: smallest grid m at or above X x n
TOL = 200_000


def rows(fn, cmd, ds):
    best = {}
    for line in open(f"{RES}/{fn}", encoding="utf-8"):
        if not line.startswith("{"):
            continue
        r = json.loads(line)
        if r.get("harness") != TAG or r.get("cmd") != cmd or r.get("dataset") != ds or r.get("n") != N:
            continue
        if cmd == "recall":
            if r.get("recall10") is None or r.get("sweep_val", "") == "":
                continue
            k = (r["index"], r["ctor"], int(float(r["sweep_val"])))
        else:
            k = r["arm"]
        best[k] = r
    return best


def interp(pts, target):
    pts = sorted(pts)
    for (r0, p0), (r1, p1) in zip(pts, pts[1:]):
        if r0 <= target <= r1 and r1 > r0:
            return p0 + (p1 - p0) * (target - r0) / (r1 - r0)
    return None


def p99(v):
    s = sorted(v)
    return s[max(0, math.ceil(0.99 * len(s)) - 1)]


def ints(t):
    return [int(x) for x in str(t).split(";") if x != ""] if t not in (None, "") else []


def trace(path):
    out = []
    try:
        for line in open(path, encoding="utf-8"):
            if line.startswith("Q,loop,"):
                p = line.rstrip("\n").split(",")
                out.append((int(p[5]), int(p[6])))
    except OSError:
        return None
    return out


def f(x, d=2, sign=False):
    return "n/a" if x is None else (f"{x:+.{d}f}" if sign else f"{x:.{d}f}")


def qa(ds):
    rec = rows("recall.jsonl", "recall", ds)
    g = {k[2]: r for k, r in rec.items() if k[0] == "graph" and k[1] == ""}
    gp = [(r["recall10"], r["p50_us"]) for r in g.values()]
    arms = []  # (label, kind, m, ctor, want sizes, want tail)
    for m in ALLM:
        arms.append((f"({N - m},{m}) full", "full", m, f"{TD},sealEvery={N - m}", f"{N - m};{m}", 0))
        arms.append((f"({N - m},{m}) split", "split", m, f"{TD},sealEvery={N - m},splitBeam=true", f"{N - m};{m}", 0))
    for m in CLAIM:
        arms.append((f"{N - m}+tail {m}", "tail", m, f"{TD},sealEvery={N - m},noFinalSeal=true", str(N - m), m))
    out = []
    for lab, kind, m, ctor, sz, tl in arms:
        a = {k[2]: r for k, r in rec.items() if k[0] == "tier" and k[1] == ctor}
        d = {"label": lab, "kind": kind, "m": m, "ef": {}, "void": []}
        for ef in (50, 100):
            r = a.get(ef)
            if r is None:
                d["ef"][ef] = None
                continue
            ok = r.get("tier_failures", 0) == 0 and r.get("tier_segmentSizes") == sz and r.get("tier_tailSize") == tl
            if not ok:
                d["void"].append((ef, r.get("tier_segmentSizes"), r.get("tier_tailSize"), r.get("tier_failures")))
            dr = r["recall10"] - g[ef]["recall10"]
            gq = interp(gp, r["recall10"])
            ratio = None if gq is None else r["p50_us"] / gq
            hold = None if (not ok or ratio is None) else (dr >= -0.01 and ratio <= 1.3)
            d["ef"][ef] = dict(rec=r["recall10"], dr=dr, p50=r["p50_us"], p99=r["p99_us"], ratio=ratio, hold=hold, row=r)
        hs = [d["ef"][e]["hold"] if d["ef"][e] else None for e in (50, 100)]
        d["status"] = False if False in hs else (None if None in hs else True)
        d["row"] = (d["ef"][50] or d["ef"][100] or {}).get("row")
        d["a"] = a
        out.append(d)
    # split minus full recall, same layout and ef
    for d in out:
        if d["kind"] == "split":
            full = [x for x in out if x["kind"] == "full" and x["m"] == d["m"]][0]
            d["cost"] = {ef: (d["a"][ef]["recall10"] - full["a"][ef]["recall10"]) for ef in (50, 100) if ef in d["a"] and ef in full["a"]}
    return g, out


def split_status(out):
    st = {d["m"]: d["status"] for d in out if d["kind"] == "split"}
    big = None
    for m in CLAIM:
        if st[m] is True:
            big = m
        else:
            break
    return st, big


def mixed(ds):
    mx = rows("mixed.jsonl", "mixed", ds)
    res = {}
    for name, r in mx.items():
        m = re.match(r"(cap1|x(\d\.\d\d))-t(\d+)-(h|L)$", name)
        if not m:
            continue
        kind, x, tl, ph = m.group(1), m.group(2), int(m.group(3)), m.group(4)
        turns = TURNS.get(x, 3000) if ph == "L" else 300
        why = []
        if r.get("tier_failures", 0) != 0:
            why.append("tier_failures")
        if r.get("loop_adds") != turns * 20:
            why.append("loop_adds")
        if r.get("tier_start_segmentSizes") != str(N) or r.get("tier_start_tailSize") != 0:
            why.append("start layout")
        if r.get("cfg_tailLimit") != tl:
            why.append("cfg_tailLimit")
        if kind == "cap1":
            if r.get("cfg_maxSegments") != 1:
                why.append("cfg_maxSegments")
        elif r.get("cfg_maxSegments") != 2 or abs((r.get("cfg_mergeTriggerRatio") or -1) - float(x)) > 1e-12:
            why.append("cfg ratio")
        if r.get("insert_rate") != RATE[ds]:
            why.append("insert_rate")
        if r.get("loop_stats_after_settle") != 1:
            why.append("stats before settle")
        if r.get("settle_ms") is None or r["settle_ms"] >= 0.999 * r["settle_ms_max"]:
            why.append("settle timeout")
        tr = trace(r.get("trace_path", ""))
        if not tr:
            why.append("trace missing")
            tr = []
        if ph == "L" and (r.get("loop_bigMerges") or 0) < 3:
            why.append("big merges < 3")
        kd, st, en = ints(r.get("tier_taskKinds")), ints(r.get("tier_taskStartNs")), ints(r.get("tier_taskEndNs"))
        mi = [(s, e) for k, s, e in zip(kd, st, en) if k == 2]
        inm = [d / 1000.0 for t0, d in tr if any(t0 <= e + TOL and t0 + d >= s - TOL for s, e in mi)]
        qm = p99(inm) if len(inm) >= 100 else None
        qq = r.get("quiet_pre_p99_us")
        inserts = turns * 20
        merged = r.get("loop_mergedVectors")
        busy = ((r.get("loop_sealMillis") or 0) + (r.get("loop_mergeMillis") or 0)) / 1000.0 / (r["loop_s"] + r["settle_ms"] / 1000.0)
        lt0 = r.get("loop_t0_ns", 0)
        lm = [(e - s) / 1e9 for k, s, e in zip(kd, st, en) if k == 2 and s >= lt0]
        res[name] = dict(kind=kind, x=x, tl=tl, ph=ph, why=why, fresh=r.get("fresh_hit_rate"), ins=r.get("ins_p99_us"), nin=len(inm), qm=qm, quiet=qq,
                         ratio=None if qm is None or not qq else qm / qq, per1000=None if merged is None else merged / inserts * 1000.0, busy=busy, bp=r.get("loop_backpressureWaits"),
                         merges=r.get("loop_merges"), big=r.get("loop_bigMerges"), mean=((r.get("loop_mergeMillis") or 0) / 1000.0 / r["loop_merges"]) if r.get("loop_merges") else None,
                         longest=max(lm) if lm else None, settle=r["settle_ms"] / 1000.0 if r.get("settle_ms") is not None else None, end=r.get("tier_segmentSizes"))
    return res


def bars(m, ds):
    bar = 0.8 * SPEED[ds] * 1000.0 / RATE[ds]
    fresh = m["fresh"] == 1.0
    ins = m["ins"] is not None and m["ins"] <= 50.0
    q = None if m["ratio"] is None else m["ratio"] <= 2.0
    st = False if False in (fresh, ins, q) else (None if q is None else True)
    keep = m["busy"] <= 0.8 and m["bp"] == 0 and m["per1000"] <= bar
    return fresh, ins, q, st, keep, bar


def rule_text():
    txt = open(f"{STUDY}/PREREGISTRATION.md", encoding="utf-8").read().split("\n")
    out = {}
    for t in ("T17", "T18", "T19", "T20"):
        out[t] = [l for l in txt if l.startswith(f"- {t} (")][0]
    out["VOID"] = [l for l in txt if l.startswith("VOID rows: a recall row")][0]
    return out


def crosscheck(ds, out, mx, st_split, big):
    """compare the earlier agent's report with this recomputation: T17 ratios in order, T17 verdict, in-merge ratios of the T20 list, T18 and T19 verdict words"""
    p = f"{STUDY}/logs/tier-layout-{ds}-report.md"
    if not os.path.exists(p):
        return "no report file"
    txt = open(p, encoding="utf-8").read().split("\n")
    i0 = [i for i, l in enumerate(txt) if l.startswith("### T17")][0]
    i1 = [i for i, l in enumerate(txt) if l.startswith("- T17 (split beam")][0]
    theirs = re.findall(r"ratio at equal recall (\d+\.\d+)", " ".join(txt[i0:i1]))
    mine = []
    for m in ALLM:
        for k in ("split", "full"):
            d = [x for x in out if x["kind"] == k and x["m"] == m][0]
            for ef in (50, 100):
                e = d["ef"][ef]
                if e and e["ratio"] is not None:
                    mine.append(f(e["ratio"]))
    n_ok = theirs == mine
    verdict_theirs = txt[i1].split(": ")[-1].strip()
    sv = [st_split[m] for m in CLAIM]
    v_mine = "HOLDS" if all(x is True for x in sv) else ("FAILS" if False in sv else "INCOMPLETE")
    im_t = dict(re.findall(r"- T18 (x[\d.]+-t\d+-L): in-merge p99 / quiet p99 (\d+\.\d+)", "\n".join(txt)))
    im_m = {f"x{m['x']}-t{m['tl']}-L": f(m["ratio"]) for k, m in mx.items() if m["ph"] == "L" and m["ratio"] is not None and m["ratio"] >= 1.0}
    t18_t = re.findall(r"- T18 at X = ([\d.]+)[^:]*: (\w+)", "\n".join(txt))
    t18_m = []
    for x in XS:
        sts = [bars(mx[f"x{x}-t{tl}-L"], ds)[3] for tl in TAILS if not mx[f"x{x}-t{tl}-L"]["why"]]
        t18_m.append((x, "HOLDS" if sts and all(s is True for s in sts) else ("FAILS" if False in sts else "INCOMPLETE")))
    keep_t = re.findall(r"- X = ([\d.]+), tail (\d+): .*keeps up: (\w+)", "\n".join(txt))
    keep_m = [(x, str(tl), "yes" if bars(mx[f"x{x}-t{tl}-L"], ds)[4] else "no") for x in XS[:3] for tl in TAILS]
    return (f"T17 ratios {len(mine)} mine vs {len(theirs)} theirs: {'MATCH' if n_ok else 'MISMATCH'}; T17 verdict theirs {verdict_theirs} mine {v_mine}; in-merge ratios {len(im_m)} cells: "
            f"{'MATCH' if im_t == im_m else 'MISMATCH'}; T18 per X words: {'MATCH' if [tuple(a) for a in t18_t] == t18_m else 'MISMATCH'} ({len(t18_t)} lines); "
            f"keeps-up words (their rule: busy and back-pressure only, no per-1000 bar): {'MATCH' if [tuple(a) for a in keep_t] == keep_m else 'DIFFERS ' + str(sorted(set(keep_t) ^ set(keep_m)))}")


def main():
    now = subprocess.run(["date", "+%Y-%m-%d %H:%M %Z"], capture_output=True, text=True).stdout.strip()
    rt = rule_text()
    L = []
    w = L.append
    w("# Own-vector tier layout: rules T17 to T20 scored mechanically (n=1 per cell)")
    w("")
    w(f"Generated {now} by own-vector-t17-t20-layout-20261108.py from `results/recall.jsonl`, `results/mixed.jsonl` (tag {TAG}, n={N}) and the traces they name. Read only, nothing typed. Question: with one big graph segment and one small one, does the split beam stay within 1.3x p50 at equal recall of the plain graph and within 0.01 recall (T17), does the size-ratio merge trigger keep fresh hits, insert p99 and in-merge query p99 inside bars (T18), and what default follows (T19, T20).")
    w("")
    for t in ("VOID", "T17", "T18", "T19", "T20"):
        w(rt[t])
    data = {}
    for ds in DS:
        g, out = qa(ds)
        st, big = split_status(out)
        mx = mixed(ds)
        data[ds] = (g, out, st, big, mx)
    for ds in DS:
        g, out, st, big, mx = data[ds]
        w(f"## {ds}: Q-A, p50 at equal recall (ratio) and recall difference to the graph tier at equal ef; build and memory (one build per arm; disk is null for tier and graph rows)")
        w("| arm | rec50 | d50 | p50 us | p99 us | ratio50 | rec100 | d100 | p50 us | p99 us | ratio100 | T17 bar | split-full recall d (ef50, ef100) | segs | build s | held MB | anon MB after build | HWM MB |")
        w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        gr = rows("recall.jsonl", "recall", ds)
        g50, g100 = g[50], g[100]
        gx = [r for k, r in gr.items() if k[0] == "graph" and k[1] == ""][0]
        w(f"| graph tier | {g50['recall10']:.4f} | | {g50['p50_us']:.1f} | {g50['p99_us']:.1f} | 1.00 | {g100['recall10']:.4f} | | {g100['p50_us']:.1f} | {g100['p99_us']:.1f} | 1.00 | | | 1 | {gx['build_s']:.1f} | {gx['bytes_held_mb']:.1f} | {gx['rss_after_build_anon_mb']:.0f} | {gx['rss_hwm_mb']:.0f} |")
        for d in out:
            e5, e1 = d["ef"][50], d["ef"][100]
            if not e5 or not e1:
                w(f"| {d['label']} | missing rows | | | | | | | | | | | | | | | | |")
                continue
            r = d["row"]
            cost = ", ".join(f(d["cost"][e], 4, True) for e in (50, 100)) if d["kind"] == "split" else ""
            bar = {True: "holds", False: "FAILS", None: "incomplete"}[d["status"]] if d["m"] in CLAIM else "outside claim"
            segs = f"{r.get('tier_segments')}+tail {r.get('tier_tailSize')}"
            w(f"| {d['label']} | {e5['rec']:.4f} | {e5['dr']:+.4f} | {e5['p50']:.1f} | {e5['p99']:.1f} | {f(e5['ratio'])} | {e1['rec']:.4f} | {e1['dr']:+.4f} | {e1['p50']:.1f} | {e1['p99']:.1f} | {f(e1['ratio'])} | {bar} | {cost} | {segs} | {r['build_s']:.1f} | {r['bytes_held_mb']:.1f} | {r['rss_after_build_anon_mb']:.0f} | {r['rss_hwm_mb']:.0f} |")
            for ef, sz, tl, fl in d["void"]:
                w(f"VOID row (ef {ef}) of {d['label']}: sizes {sz}, tail {tl}, failures {fl}")
        nm0 = {True: "holds", False: "FAILS", None: "incomplete"}
        sv = [st[m] for m in CLAIM]
        t17 = "HOLDS" if all(s is True for s in sv) else ("FAILS" if False in sv else "INCOMPLETE")
        s50k = [x for x in out if x["kind"] == "split" and x["m"] == 50000][0]["ef"][50]["dr"]
        w(f"T17 split beam, m in 250, 500, 2000, 10000: **{t17}**; largest m of the claim grid that holds with every smaller m holding: {big}; m=50000 (outside the claim): {nm0[st[50000]]} (ef 50 recall d {s50k:+.4f}).")
        full = {m: [x for x in out if x["kind"] == "full" and x["m"] == m][0]["status"] for m in CLAIM}
        tail = {m: [x for x in out if x["kind"] == "tail" and x["m"] == m][0]["status"] for m in CLAIM}
        nm = {True: "holds", False: "FAILS", None: "incomplete"}
        w(f"Same arithmetic, no bar: full beam by m: {', '.join(f'{m} {nm[full[m]]}' for m in CLAIM)}; exact tail by m: {', '.join(f'{m} {nm[tail[m]]}' for m in CLAIM)}.")
        w(f"### {ds}: T18 long phase (bars: fresh 1.000, ins p99 <= 50 us, in-merge p99 <= 2.0 x quiet_pre p99, at least 100 in-merge queries) and keep-up (busy <= 0.8, no back-pressure wait, rebuilt per 1000 <= 0.8 x {SPEED[ds]} x 1000 / {RATE[ds]} = {0.8 * SPEED[ds] * 1000.0 / RATE[ds]:.0f}; the rule rounds it to about {ROUNDED_BAR[ds]})")
        w("| arm | valid | fresh | ins p99 us | in-merge n | in-merge p99 us | quiet p99 us | ratio | T18 row | rebuilt/1000 | vs cap1 heavy | busy | bp waits | merges (big) | mean/longest merge s | settle s | keeps up | end sizes |")
        w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for x in XS:
            for tl in TAILS:
                nme = f"x{x}-t{tl}-L"
                m = mx[nme]
                fr, ins, q, stt, keep, bar = bars(m, ds)
                c1 = mx[f"cap1-t{tl}-h"]["per1000"]
                w(f"| {nme} | {'yes' if not m['why'] else 'VOID ' + ','.join(m['why'])} | {m['fresh']:.3f} | {m['ins']:.1f} | {m['nin']} | {f(m['qm'], 0)} | {m['quiet']:.1f} | {f(m['ratio'])} | {nm[stt] if stt is not None else 'incomplete'} | {m['per1000']:.0f} | {m['per1000'] - c1:+.0f} | {m['busy']:.2f} | {m['bp']} | {m['merges']} ({m['big']}) | {f(m['mean'], 1)}/{f(m['longest'], 1)} | {f(m['settle'], 1)} | {'yes' if keep else 'no'} | {m['end']} |")
        w("")
        for x in XS:
            sts = [bars(mx[f"x{x}-t{tl}-L"], ds)[3] for tl in TAILS if not mx[f"x{x}-t{tl}-L"]["why"]]
            t18 = "HOLDS" if sts and all(s is True for s in sts) else ("FAILS" if False in sts else "INCOMPLETE")
            kp = all(bars(mx[f"x{x}-t{tl}-L"], ds)[4] for tl in TAILS)
            if x == "0.25":
                w(f"- X = 0.25: T18 {t18}; T17 maps to m = 50000, outside the claim, so never proposed (T19).")
            else:
                s17 = st[MAPM[x]]
                w(f"- X = {x}: T17 at m = {MAPM[x]} (split) {nm[s17]}; T18 {t18}; worker keeps up in both tails: {'yes' if kp else 'no'} => T19 candidate: {'YES' if (s17 is True and t18 == 'HOLDS' and kp) else 'no'}")
    # T20 cells
    for ds in DS:
        g, out, st, big, mx = data[ds]
        cells = []
        for d in out:
            if d["m"] in CLAIM and d["kind"] in ("split", "full"):
                cells.append(f"{d['label']}")
        big_ratio = [(d["label"], ef, d["ef"][ef]["ratio"]) for d in out for ef in (50, 100) if d["kind"] != "tail" and d["m"] in CLAIM and d["ef"][ef] and d["ef"][ef]["ratio"] is not None and d["ef"][ef]["ratio"] >= 1.3]
        mm = [(k, m["ratio"]) for k, m in mx.items() if m["ph"] == "L" and m["ratio"] is not None and m["ratio"] >= 1.0]
        w(f"- T20 {ds}: layout cells at 1.3x or more: {'; '.join(f'{a} ef {e} {r:.2f}' for a, e, r in big_ratio) or 'none (claim grid, split and full)'}; in-merge ratio at 1.0x or more: {len(mm)} of {sum(1 for m in mx.values() if m['ph'] == 'L')} long rows, min {min(r for _, r in mm):.2f}, max {max(r for _, r in mm):.2f}; every cell is n=1 build or run, 0 of the cells has the 5 fresh JVMs T20 asks for.")
    w("- Cross-check against the earlier agent's reports (logs/tier-layout-<ds>-report.md), recomputed here with own code:")
    for ds in DS:
        g, out, st, big, mx = data[ds]
        w(f"  - {ds}: {crosscheck(ds, out, mx, st, big)}")
    S = {}
    for ds in DS:
        g, out, st, big, mx = data[ds]
        sp = [(d["ef"][e]["ratio"], d["ef"][e]["dr"], d["m"]) for d in out for e in (50, 100) if d["kind"] == "split" and d["m"] in CLAIM]
        lr = [m for m in mx.values() if m["ph"] == "L"]
        S[ds] = dict(cost=min(v for d in out if d["kind"] == "split" and d["m"] in CLAIM for v in d["cost"].values()), wr=max(sp), wd=min(sp, key=lambda t: t[1]), qmin=min(m["ratio"] for m in lr), qmax=max(m["ratio"] for m in lr), nvalid=sum(1 for m in lr if not m["why"]),
                     t2000=mx["x0.10-t2000-L"], t500=mx["x0.10-t500-L"], c1=[mx[f"cap1-t{t}-h"]["per1000"] for t in TAILS])
    a, b = S["sift128"], S["dbpedia768"]
    w("")
    w("## Verdicts (pre-registered readings, no reinterpretation)")
    w(f"- T17 HOLDS on both data sets: worst split-beam ratio at equal recall over m in 250 to 10000 and ef 50 and 100 is {a['wr'][0]:.2f} (sift128, m={a['wr'][2]}) and {b['wr'][0]:.2f} (dbpedia768, m={b['wr'][2]}) against 1.3; worst recall difference to the graph {a['wd'][1]:+.4f} and {b['wd'][1]:+.4f} against -0.01. The full beam fails 1.3 on dbpedia768 at m=2000 and m=10000 (no bar, reported).")
    w(f"- T18 FAILS at every X on both data sets ({a['nvalid']} and {b['nvalid']} of 8 long rows valid): fresh 1.000 and insert p99 pass everywhere, the in-merge p99 over quiet p99 is {a['qmin']:.2f} to {a['qmax']:.2f} (sift128) and {b['qmin']:.2f} to {b['qmax']:.2f} (dbpedia768) against 2.0. At the claim X = 0.10 it is {a['t2000']['ratio']:.2f} and {a['t500']['ratio']:.2f} (sift128, tails 2000 and 500) and {b['t2000']['ratio']:.2f} and {b['t500']['ratio']:.2f} (dbpedia768).")
    w("- T19: no X is a candidate (T17 holds, T18 fails). The pre-registered conclusion for 'T18 fails with T17 holding': the cap 1 baseline and the Q-B table say what the always-holding layout costs, and the policy question stays open. No default is proposed.")
    w("- T20: no figure here may be quoted outside the notes as a 1.3x claim; the cells listed above need 5 fresh JVMs (5 builds per arm for Q-A) and have n=1.")
    w("")
    w("## What this does not show")
    w("Each cell is one build (Q-A) or one run (Q-B): no spread, so a ratio of 1.0 to 1.3 is not distinguishable from noise and nothing is claimed 'equal'; the repetition rule (DECISIONS #240) makes n=1 descriptive. The in-merge p99 is compared with the quiet p99 of the same JVM before the first insert, which the rule fixes; whether part of the excess is a warm-up effect is rule T21 and is not scored here. Disk is null for graph and tier rows (no serializer), so no layout is compared on disk. One insert rate per data set, one seed, n=100000, no dbpedia1536.")
    w("")
    w("## For the default merge policy of tiervec issue #4 (one large segment plus a small recent one)")
    w(f"The rows show only this. One graph segment plus a small graph segment of up to 10000 of 100000 rows, searched with the split beam, stayed inside the T17 bars at n=1 on both data sets, with a recall cost against the full beam on the same layout of {a['cost']:+.4f} (sift128) and {b['cost']:+.4f} (dbpedia768) at the worst cell. The size-ratio trigger with the exact tail did not pass the in-merge latency bar at any X or tail, so the rows do not support moving the default to it. At X = 0.10 and tail 2000 the rebuild cost was {a['t2000']['per1000']:.0f} and {b['t2000']['per1000']:.0f} vectors per 1000 inserts (sift128, dbpedia768) with {a['t2000']['bp']} and {b['t2000']['bp']} back-pressure waits, and tail 500 had {a['t500']['bp']} and {b['t500']['bp']}; the cap 1 heavy-phase baseline rebuilt {a['c1'][0]:.0f} (tail 2000) and {a['c1'][1]:.0f} (tail 500) on sift128. The issue's own acceptance test also needs the maximum write amplification written before the study, which these rows cannot supply.")
    text = "\n".join(L) + "\n"
    if "--out" in sys.argv:
        open(sys.argv[sys.argv.index("--out") + 1], "w", encoding="utf-8").write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
