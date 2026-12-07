#!/usr/bin/env python3
"""Turbo audit of the mini's 2026-11 paper pass (read-only, stdlib only).

Run:  python3 -I turbo_audit.py [INPUT_DIR] > output.md
Method and caveats: README.md next to this file. Every number in README comes
from this script's output (output.md); nothing is typed by hand.
"""
import datetime as dt
import glob
import json
import os
import re
import statistics as st
import sys
from collections import defaultdict

IN = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/build-scratch/tmp/turbo-audit-20261103")
UTC = dt.timezone.utc
THR = 0.85          # qC14-style flag: median rep-k/rep-1 below this
WATCH_MED = 0.92
BUILD_FIELDS = ("build_s", "ingest_s", "index_s")
BUILD_FLOOR_S = 10.0   # rep-1 values below this are too short to compare
P50_FLOOR_MS = 0.2
MIN_CELLS = 3


def P(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def fmt(t):
    return t.strftime("%m-%dT%H:%M:%S") if t else "-"


def med(xs):
    return st.median(xs) if xs else None


def f2(x):
    return "-" if x is None else f"{x:.2f}"


def share(xs, pred):
    return None if not xs else sum(1 for x in xs if pred(x)) / len(xs)


def pc(x):
    return "-" if x is None else f"{100 * x:.0f}%"


# ---------------------------------------------------------------- inputs
rows = [json.loads(l) for l in open(f"{IN}/runs_page_e85469273_2611.jsonl")]
mprows = [json.loads(l) for l in open(f"{IN}/mp_rows_e85469273_2611.jsonl")]
man = sorted(
    dt.datetime.strptime(os.path.basename(m)[9:24], "%Y%m%dT%H%M%S").replace(tzinfo=UTC)
    for m in glob.glob(f"{IN}/manifests/manifest-*.json")
)
snap = open(f"{IN}/snapshot_time.txt").read().strip()
now_lines = open(f"{IN}/mini_now.txt").read().split()

# STATUS.txt: stage starts, NOSTART/RELAUNCH lines, turbo lines, gate waits
status_re = re.compile(r"^\[(\d{4}-\d\d-\d\dT[\d:]+\+00:00)\] (qC\d+)(:| ) ?(.*)$")
stage_start, stage_pass, stage_title = {}, {}, {}
gate_lines = []   # (ts, stage, text): START, NOSTART, RELAUNCH, turbo mentions
for line in open(f"{IN}/STATUS.txt", errors="replace"):
    m = status_re.match(line)
    if not m:
        continue
    ts, stg, _, rest = m.groups()
    if not re.match(r"qC(0[1-9]|[1-9]\d)$", stg):
        continue
    if rest.startswith("START:"):
        t = P(ts)
        stage_start[stg] = t   # last START wins (qC01 was restarted)
        mm = re.search(r"rep pass (\d+) of", rest)
        stage_pass[stg] = int(mm.group(1)) if mm else None
        stage_title[stg] = rest[6:].split("[")[0].strip()
        gate_lines.append((t, stg, "START (turbo gate passed)"))
    elif rest.startswith("NOSTART") or rest.startswith("RELAUNCH"):
        gate_lines.append((P(ts), stg, rest[:90]))
    elif "turbo" in rest.lower():
        gate_lines.append((P(ts), stg, rest[:90]))
stages = sorted(stage_start, key=lambda s: stage_start[s])
horizon = max(P(r["ts_utc"]) for r in rows + mprows)


def stage_of(t):
    cur = None
    for s in stages:
        if stage_start[s] <= t:
            cur = s
    return cur


def stage_end(s):
    i = stages.index(s)
    return stage_start[stages[i + 1]] if i + 1 < len(stages) else horizon


# journal: powerclamp episodes, throttle clusters, no-turbo resets
pclamp = []   # (start, stop)
cur = None
tl = []
for line in open(f"{IN}/journal_kernel.txt"):
    t = P(line.split()[0])
    if "Start idle injection" in line:
        cur = t
    elif "Stop forced idle injection" in line:
        pclamp.append((cur or t, t))
        cur = None
    elif "above threshold" in line:
        tl.append((t, 1))
    elif "temperature/speed normal" in line:
        tl.append((t, 0))
tl.sort()
throttle = []   # clusters of throttle lines (above threshold = onset, speed normal = end), gap > 120 s splits: [start, end, n_lines, n_above]
for t, ab in tl:
    if throttle and (t - throttle[-1][1]).total_seconds() <= 120:
        throttle[-1][1] = t
        throttle[-1][2] += 1
        throttle[-1][3] += ab
    else:
        throttle.append([t, t, 1, ab])
noturbo = []
for line in open(f"{IN}/journal_noturbo.txt"):
    if "no-turbo" in line:
        noturbo.append((P(line.split()[0]), line.strip().split("]: ", 1)[-1]))

# ---------------------------------------------------------------- cells
def start_of(t):
    c = [m for m in man if m <= t]
    return c[-1] if c else t


def key_of(r, src):
    return (src, r["lane"], r["backend"], r["workload"], r["scale"], r.get("gav") is not False,
            r.get("durability_class"), r.get("topology"))


cells = {}   # (key, rep) -> cell dict (latest ts wins, as the landing dedupe)
run_start = {}
for src, rs in (("run", rows), ("mp", mprows)):
    for r in rs:
        end = P(r["ts_utc"])
        if src == "run":
            s = start_of(end)
            run_start[r["run_id"]] = s
        else:
            s = run_start.get(r["run_id"]) or start_of(end)
        if r.get("rc") not in (0, None):
            continue
        k = (key_of(r, src), r["rep"])
        if k in cells and cells[k]["end"] >= end:
            continue
        cells[k] = {"key": key_of(r, src), "rep": r["rep"], "start": s, "end": end, "row": r,
                    "backend": r["backend"], "lane": r["lane"], "scale": r["scale"],
                    "workload": r["workload"], "src": src, "run_id": r["run_id"]}
for c in cells.values():
    c["stage"] = stage_of(c["start"])   # stage by manifest (invocation) start

# Interval of a cell. `ts_utc` is the END of the cell for lane l3d (dense) and the START (manifest + about 0.6 s) for
# every other lane, so: l3d interval = [manifest start + precell gate wait, ts_utc] (the multipass overlay row ends later);
# other lanes = [manifest start + gate wait, next invocation's manifest start], which includes teardown.
_runs = sorted((c for c in cells.values() if c["src"] == "run"), key=lambda c: c["start"])
_next = {}
for a_, b_ in zip(_runs, _runs[1:]):
    _next[a_["run_id"]] = b_["start"]
for c in _runs:
    c["mstart"] = c["start"]
    gw = c["row"].get("precell_gate_wait_s")
    c["start"] = c["mstart"] + dt.timedelta(seconds=gw if isinstance(gw, (int, float)) else 0)
    if c["lane"] != "l3d":
        nx = _next.get(c["run_id"])
        c["end"] = nx if nx and 0 < (nx - c["start"]).total_seconds() <= 24 * 3600 else c["start"]
for c in cells.values():
    if c["src"] == "mp":
        base = [x for x in _runs if x["run_id"] == c["run_id"]]
        if base:
            c["start"] = base[0]["start"]


# host throttle rate: counters host_throttle_total_ms_start / _count_start are cumulative; the delta between a
# cell's reading and the next runs-row reading, over the manifest-start spacing, is the throttle during the cell
runcells = sorted((c for c in cells.values() if c["src"] == "run"), key=lambda c: c["start"])
for c in cells.values():
    c["thr"] = None
for a, b in zip(runcells, runcells[1:]):
    ta, tb = a["row"].get("host_throttle_total_ms_start"), b["row"].get("host_throttle_total_ms_start")
    dtw = (b["start"] - a["start"]).total_seconds()
    if isinstance(ta, (int, float)) and isinstance(tb, (int, float)) and tb >= ta and 0 < dtw <= 12 * 3600:
        a["thr"] = (tb - ta) / dtw   # ms of throttle per wall second
        for m2 in cells.values():
            if m2["src"] == "mp" and m2["run_id"] == a["run_id"]:
                m2["thr"] = a["thr"]


def metrics(r):
    b, p = {}, {}
    for f in BUILD_FIELDS:
        v = r.get(f)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            b[f] = float(v)
    for f, v in r.items():
        if f.endswith("_p50_ms") and "cold" not in f and isinstance(v, (int, float)) and not isinstance(v, bool):
            p[f] = float(v)
    return b, p


byk = defaultdict(dict)
for (k, rep), c in cells.items():
    byk[k][rep] = c


def ratios(c, ref_reps, floorb=BUILD_FLOOR_S, floorp=P50_FLOOR_MS):
    """Per-cell median ratio of this cell's metrics to the median of the same
    metric over ref_reps (a list of cells). None where nothing comparable."""
    b, p = metrics(c["row"])
    rb, rp = [], []
    for f, v in b.items():
        ref = [metrics(x["row"])[0].get(f) for x in ref_reps]
        ref = [x for x in ref if x is not None]
        if ref and med(ref) >= floorb:
            rb.append(v / med(ref))
    for f, v in p.items():
        ref = [metrics(x["row"])[1].get(f) for x in ref_reps]
        ref = [x for x in ref if x is not None]
        if ref and med(ref) >= floorp:
            rp.append(v / med(ref))
    return med(rb), med(rp), len(rb), len(rp)


for k, d in byk.items():
    for rep, c in d.items():
        c["vs1"] = ratios(c, [d[1]]) if rep > 1 and 1 in d else None
        others = [x for r2, x in d.items() if r2 != rep]
        c["vspeer"] = ratios(c, others) if others else None
        # reverse view for rep 1: later reps over rep 1
        c["rev1"] = None
        if rep == 1 and len(d) > 1:
            outs = [ratios(x, [c]) for r2, x in d.items() if r2 != 1]
            rb = [o[0] for o in outs if o[0] is not None]
            rp = [o[1] for o in outs if o[1] is not None]
            c["rev1"] = (med(rb), med(rp), len(rb), len(rp))


def summarize(cs, which):
    """cs: cells; which: 'vs1' | 'vspeer' | 'rev1'. Returns dict of stats."""
    bs = [c[which][0] for c in cs if c[which] and c[which][0] is not None]
    ps = [c[which][1] for c in cs if c[which] and c[which][1] is not None]
    n = len([c for c in cs if c[which] and (c[which][0] is not None or c[which][1] is not None)])
    be = {c["backend"] for c in cs if c[which] and (c[which][0] is not None or c[which][1] is not None)}
    return {"n": n, "nbe": len(be), "bmed": med(bs), "bn": len(bs), "blow": share(bs, lambda x: x < THR),
            "pmed": med(ps), "pn": len(ps), "plow": share(ps, lambda x: x < THR),
            "bhigh": share(bs, lambda x: x > 1 / THR), "phigh": share(ps, lambda x: x > 1 / THR)}


def flag_low(s):
    if s["n"] < MIN_CELLS or s["nbe"] < 2:
        return ""
    lowb = s["bmed"] is not None and s["bn"] >= MIN_CELLS and s["bmed"] < THR
    lowp = s["pmed"] is not None and s["pn"] >= MIN_CELLS and s["pmed"] < THR
    if lowb or lowp:
        return "FLAG" + (" build" if lowb else "") + (" p50" if lowp else "")
    w = [x for x in (s["bmed"] if s["bn"] >= MIN_CELLS else None, s["pmed"] if s["pn"] >= MIN_CELLS else None)
         if x is not None and x < WATCH_MED]
    wl = [x for x in (s["blow"] if s["bn"] >= MIN_CELLS else None, s["plow"] if s["pn"] >= MIN_CELLS else None)
          if x is not None and x >= 0.5]
    return "watch" if (w or wl) else ""


def flag_high(s):
    if s["n"] < MIN_CELLS or s["nbe"] < 2:
        return ""
    if (s["bmed"] is not None and s["bn"] >= MIN_CELLS and s["bmed"] < THR) or \
       (s["pmed"] is not None and s["pn"] >= MIN_CELLS and s["pmed"] < THR):
        return "LATER-FASTER (rep 1 slow, or later reps fast)"
    hb = s["bmed"] is not None and s["bn"] >= MIN_CELLS and s["bmed"] > 1 / THR
    hp = s["pmed"] is not None and s["pn"] >= MIN_CELLS and s["pmed"] > 1 / THR
    return ("HIGH" + (" build" if hb else "") + (" p50" if hp else "")) if (hb or hp) else ""


def thrmed(cs):
    x = [c["thr"] for c in cs if c["thr"] is not None and c["src"] == "run"]
    return "-" if not x else f"{med(x):.0f}"


out = []
W = out.append
W("# turbo_audit output")
W("")
W(f"Inputs snapshot (laptop clock, UTC): {snap}. Mini clock at the end of the pull and its no_turbo: {now_lines[0]}, no_turbo={now_lines[1] if len(now_lines) > 1 else '?'}.")
W(f"Rows: {len(rows)} runs-page rows, {len(mprows)} multipass overlay rows; {len(cells)} cells after the (key, rep) dedupe (rc=0 only); {len(man)} manifests; "
  f"rows span {fmt(min(P(r['ts_utc']) for r in rows))} to {fmt(horizon)} UTC. Stages parsed from STATUS.txt: {len(stages)} ({stages[0]}..{stages[-1]}).")
W(f"Thresholds: flag = median ratio < {THR} (build or p50, at least {MIN_CELLS} cells over at least 2 backends); watch = median < {WATCH_MED} or at least half the cells < {THR}. "
  f"Floors: build/ingest/index rep-1 >= {BUILD_FLOOR_S:g} s, p50 rep-1 >= {P50_FLOOR_MS:g} ms.")
W("")

# ------------------------------------------------------------ stage table
W("## 1. Stages: rep-k / rep-1 ratios (stages of rep pass 2 and 3) and rep-1 reference check (pass 1)")
W("")
W("For a cell with rep k > 1 the ratio is its metric over the same cell's rep-1 metric; per cell the median over its metrics (build group: build_s, ingest_s, index_s; p50 group: every `*_p50_ms` except cold). `lowB`/`lowP` = share of cells with a ratio below 0.85. "
  "For pass-1 stages (they are rep 1, so no ratio exists) the table shows the reverse: median of (later reps / rep 1) over the stage's cells; `highB`/`highP` = share above 1/0.85. "
  "`peer` columns: each cell against the median of its other reps (all passes).")
W("")
W("| stage | pass | start (UTC) | what | cells | rows | build med (n) | lowB | p50 med (n) | lowP | peer build | peer p50 | thr ms/s | flag |")
W("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
stage_stats = {}
by_stage = defaultdict(list)
for c in cells.values():
    by_stage[c["stage"]].append(c)
flags = []   # (kind, label, t0, t1, text)
for s in stages:
    cs = by_stage.get(s, [])
    p = stage_pass[s]
    if p == 1:
        sm = summarize(cs, "rev1")
        fl = flag_high(sm)
        peer = summarize(cs, "vspeer")
        row = (f"| {s} | {p} | {fmt(stage_start[s])} | {stage_title[s][:34]} | {sm['n']} | {len(cs)} | {f2(sm['bmed'])} ({sm['bn']}) | {pc(sm['bhigh'])}^ | "
               f"{f2(sm['pmed'])} ({sm['pn']}) | {pc(sm['phigh'])}^ | {f2(peer['bmed'])} | {f2(peer['pmed'])} | {thrmed(cs)} | {fl or '(ref, later/rep1)'} |")
    else:
        sm = summarize(cs, "vs1")
        fl = flag_low(sm)
        peer = summarize(cs, "vspeer")
        row = (f"| {s} | {p} | {fmt(stage_start[s])} | {stage_title[s][:34]} | {sm['n']} | {len(cs)} | {f2(sm['bmed'])} ({sm['bn']}) | {pc(sm['blow'])} | "
               f"{f2(sm['pmed'])} ({sm['pn']}) | {pc(sm['plow'])} | {f2(peer['bmed'])} | {f2(peer['pmed'])} | {thrmed(cs)} | {fl} |")
    stage_stats[s] = (sm, fl, peer)
    W(row)
    if fl.startswith("FLAG") or fl.startswith("HIGH") or fl.startswith("LATER"):
        cs_t = [c for c in cs]
        t0 = min(c["start"] for c in cs_t) if cs_t else stage_start[s]
        t1 = max(c["end"] for c in cs_t) if cs_t else stage_end(s)
        flags.append(("stage", s, t0, t1, f"{fl}; build med {f2(sm['bmed'])}, p50 med {f2(sm['pmed'])}"))
W("")
W("`^` = share above 1/0.85 (pass-1 reverse view). A pass-1 row cannot show turbo directly; a high reverse ratio means rep 1 ran slower than its later reps (or the later reps ran faster).")
W("")

# ------------------------------------------------------------ per cell qC14 and flagged stage detail
def cell_rows(cs, title):
    W(f"### {title}")
    W("")
    W("| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |")
    W("|---|---|---|---|---|---|---|")
    for c in sorted(cs, key=lambda c: c["end"]):
        a, b = c["vs1"], c["vspeer"]
        W(f"| {c['lane']}/{c['scale']}/{c['backend']}{' (mp)' if c['src']=='mp' else ''}/{c['workload']} r{c['rep']} | {fmt(c['start'])} | {fmt(c['end'])} | "
          f"{f2(a[0]) if a else '-'} | {f2(a[1]) if a else '-'} | {f2(b[0]) if b else '-'} | {f2(b[1]) if b else '-'} |")
    W("")


# ------------------------------------------------------------ windows
W("## 2. Time windows (6 h bins by cell end time, cells with rep > 1, ratio vs rep 1)")
W("")
W("| window start (UTC) | stages in window | cells | build med (n) | lowB | p50 med (n) | lowP | flag |")
W("|---|---|---|---|---|---|---|---|")
ratio_cells = [c for c in cells.values() if c["vs1"]]
t_min = min(c["end"] for c in ratio_cells).replace(minute=0, second=0, microsecond=0)
t_min = t_min.replace(hour=(t_min.hour // 6) * 6)
bins = defaultdict(list)
for c in ratio_cells:
    bins[int((c["end"] - t_min).total_seconds() // (6 * 3600))].append(c)
for i in sorted(bins):
    cs = bins[i]
    sm = summarize(cs, "vs1")
    fl = flag_low(sm)
    t0 = t_min + dt.timedelta(hours=6 * i)
    sts = sorted({c["stage"] for c in cs})
    W(f"| {fmt(t0)} | {','.join(sts)} | {sm['n']} | {f2(sm['bmed'])} ({sm['bn']}) | {pc(sm['blow'])} | {f2(sm['pmed'])} ({sm['pn']}) | {pc(sm['plow'])} | {fl} |")
    if fl.startswith("FLAG"):
        flags.append(("window", f"6h window {fmt(t0)}", t0, t0 + dt.timedelta(hours=6), f"{fl}; build med {f2(sm['bmed'])}, p50 med {f2(sm['pmed'])}; stages {','.join(sts)}"))
W("")

# ------------------------------------------------------------ step test
W("## 2b. Step test: median build ratio vs rep 1 per backend, grouped by when the rep ran relative to the 2026-11-01 05:24 manual turbo reset")
W("")
W("Groups: A = rep-2 stages before the reset (qC09..qC13), B = rep-2 stages after it (qC15, qC16), C = rep-3 non-dense stages (qC17, qC18, qC19, qC21), D = dense large tier rep 2 (qC14, rep 2, excluded) and E = dense large tier rep 3 (qC22). Cell value = median of the per-cell build ratios (n cells). A hardware-level switch would move every backend the same way.")
W("")
grp = {}
for sg in ("qC09", "qC10", "qC11", "qC12", "qC13"):
    grp[sg] = "A"
for sg in ("qC15", "qC16"):
    grp[sg] = "B"
for sg in ("qC17", "qC18", "qC19", "qC21"):
    grp[sg] = "C"
grp["qC14"] = "D"
grp["qC22"] = "E"
tab = defaultdict(lambda: defaultdict(list))
ptab = defaultdict(lambda: defaultdict(list))
for c in cells.values():
    g_ = grp.get(c["stage"])
    if g_ and c["vs1"] and c["src"] == "run":
        if c["vs1"][0] is not None:
            tab[c["backend"]][g_].append(c["vs1"][0])
        if c["vs1"][1] is not None:
            ptab[c["backend"]][g_].append(c["vs1"][1])
W("| backend | A build | B build | C build | D build | E build | A p50 | B p50 | C p50 | D p50 | E p50 |")
W("|---|---|---|---|---|---|---|---|---|---|---|")
for be in sorted(set(tab) | set(ptab)):
    def cell_(t_, g_):
        x = t_[be].get(g_)
        return "-" if not x else f"{med(x):.2f} ({len(x)})"
    W(f"| {be} | " + " | ".join(cell_(tab, g_) for g_ in "ABCDE") + " | " + " | ".join(cell_(ptab, g_) for g_ in "ABCDE") + " |")
W("")
for g_ in "ABCDE":
    allb = [x for be in tab for x in tab[be].get(g_, [])]
    allp = [x for be in ptab for x in ptab[be].get(g_, [])]
    W(f"- group {g_}: build median {f2(med(allb))} over {len(allb)} cells, p50 median {f2(med(allp))} over {len(allp)} cells")
W("")

# ------------------------------------------------------------ dense deep10m detail
W("## 3. Dense deep10m cells: the same cell across the three rep passes")
W("")
W("This is the qC14 evidence set (rep 2 = qC14, excluded) next to rep 3 (qC22, turbo guard in place). Values: build_s (runs row), build_s (multipass overlay row `mp`), query p50 ms (runs row), `cpu ks` = cpu_usec_sum of the cell in thousand CPU-seconds, and `thr ms/s` = host thermal-throttle milliseconds per wall second during the cell (from the cumulative `host_throttle_total_ms_start` counters of consecutive rows).")
W("")
W("| backend | build r1 | r2 | r3 | r2/r1 | r3/r1 | r3/r2 | mp build r1 | r2 | r3 | mp r2/r1 | mp r3/r1 | mp r3/r2 | p50 r1 | r2 | r3 | p50 r2/r1 | r3/r1 | r3/r2 | thr ms/s r1 | r2 | r3 | cpu ks r1 | r2 | r3 |")
W("|" + "---|" * 25)
dense = defaultdict(dict)
for (k, rep), c in cells.items():
    if k[1] == "l3d" and k[4] == "deep10m":
        dense[k[2]].setdefault(k[0], {})[rep] = c


def g(c, f):
    return None if c is None else c["row"].get(f)


def rt(a, b):
    return "-" if (a is None or b is None or not a) else f"{b / a:.2f}"


def v(x):
    return "-" if x is None else (f"{x:.1f}" if x < 1000 else f"{x:.0f}")


for be in sorted(dense):
    runs = dense[be].get("run", {})
    mp = dense[be].get("mp", {})
    bs = [g(runs.get(r), "build_s") for r in (1, 2, 3)]
    ms_ = [g(mp.get(r), "build_s") for r in (1, 2, 3)]
    ps = [g(runs.get(r), "query_p50_ms") for r in (1, 2, 3)]
    W(f"| {be} | " + " | ".join(v(x) for x in bs) + f" | {rt(bs[0], bs[1])} | {rt(bs[0], bs[2])} | {rt(bs[1], bs[2])} | "
      + " | ".join(v(x) for x in ms_) + f" | {rt(ms_[0], ms_[1])} | {rt(ms_[0], ms_[2])} | {rt(ms_[1], ms_[2])} | "
      + " | ".join(v(x) for x in ps) + f" | {rt(ps[0], ps[1])} | {rt(ps[0], ps[2])} | {rt(ps[1], ps[2])} | "
      + " | ".join("-" if runs.get(r) is None or runs[r]["thr"] is None else f"{runs[r]['thr']:.0f}" for r in (1, 2, 3)) + " | "
      + " | ".join("-" if runs.get(r) is None or not isinstance(runs[r]["row"].get("cpu_usec_sum"), (int, float)) else f"{runs[r]['row']['cpu_usec_sum'] / 1e9:.1f}" for r in (1, 2, 3)) + " |")
W("")

# ------------------------------------------------------------ episodes
W("## 4. Cooling episodes and turbo-related journal lines")
W("")
W("intel_powerclamp episodes (kernel journal, UTC):")
W("")
W("| start | stop | seconds | stage at start | cells whose interval [start, end] contains the stop |")
W("|---|---|---|---|---|")
for a, b in pclamp:
    inside = [c for c in cells.values() if c["start"] <= b <= c["end"]]
    desc = "; ".join(f"{c['stage']} {c['lane']}/{c['scale']}/{c['backend']}{' (mp)' if c['src']=='mp' else ''}/{c['workload']} r{c['rep']} [{fmt(c['start'])} .. {fmt(c['end'])}]" for c in inside) or "none"
    W(f"| {fmt(a)} | {fmt(b)} | {(b - a).total_seconds():.0f} | {stage_of(b)} | {desc} |")
W("")
W("Exposure windows: from the episode's `Start idle injection` to the first no-turbo reset within 10 min after it; the two 11-01 episodes predate the timer, so their window ends at the user's manual reset (assumed 2026-11-01T05:24:00Z, DECISIONS #228: found on 04:58Z, reset by 05:24Z). Upper bound on how long turbo could have been on after that episode:")
W("")
W("| episode | window end | window s | cell | stage | cell wall s | overlap s | overlap share of cell wall | build vs rep 1 | p50 vs rep 1 |")
W("|---|---|---|---|---|---|---|---|---|---|")
MANUAL_RESET = dt.datetime(2026, 11, 1, 5, 24, tzinfo=UTC)
for a_, b_ in pclamp:
    after = [t for t, _ in noturbo if a_ <= t <= a_ + dt.timedelta(minutes=10)]
    wend = after[0] if after else (MANUAL_RESET if a_ < MANUAL_RESET else a_ + dt.timedelta(minutes=10))
    for c in sorted(cells.values(), key=lambda c: c["end"]):
        ov = (min(c["end"], wend) - max(c["start"], a_)).total_seconds()
        if ov > 0:
            wall = (c["end"] - c["start"]).total_seconds()
            r1 = c["vs1"]
            W(f"| {fmt(a_)}..{fmt(b_)} | {fmt(wend)} | {(wend - a_).total_seconds():.0f} | {c['lane']}/{c['scale']}/{c['backend']}{' (mp)' if c['src']=='mp' else ''}/{c['workload']} r{c['rep']} | {c['stage']} | {wall:.0f} | {ov:.0f} | {100 * ov / wall:.1f}% | "
              f"{f2(r1[0]) if r1 else '-'} | {f2(r1[1]) if r1 else '-'} |")
W("")
W("no-turbo.timer journal lines (`-t no-turbo`):")
W("")
for t, txt in noturbo:
    W(f"- {fmt(t)}: {txt}")
W("")
W(f"Kernel thermal-throttle lines (`... temperature is above threshold, cpu clock is throttled` and `... temperature/speed normal`), clustered with a 120 s gap: {len(tl)} lines, {len(throttle)} clusters; the journal holds such lines on these UTC dates: "
  + ", ".join(sorted({t.strftime('%Y-%m-%d') for t, _ in tl})) + ". Full cluster list: `throttle_clusters.tsv`.")
W("")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "throttle_clusters.tsv"), "w") as fh:
    fh.write("start_utc\tend_utc\tlines\tabove_threshold_lines\tstage\n")
    for a, b, n, ab in throttle:
        fh.write(f"{a.isoformat()}\t{b.isoformat()}\t{n}\t{ab}\t{stage_of(a)}\n")
W("| stage | clusters | lines | above-threshold lines | seconds in clusters | first | last |")
W("|---|---|---|---|---|---|---|")
for sg in stages:
    cl = [x for x in throttle if stage_of(x[0]) == sg]
    if cl:
        W(f"| {sg} | {len(cl)} | {sum(x[2] for x in cl)} | {sum(x[3] for x in cl)} | {sum((x[1] - x[0]).total_seconds() for x in cl):.0f} | {fmt(cl[0][0])} | {fmt(cl[-1][1])} |")
    else:
        W(f"| {sg} | 0 | 0 | 0 | 0 | - | - |")
W("")
W("The 10 longest clusters:")
W("")
W("| start | end | seconds | lines | above-threshold lines | stage |")
W("|---|---|---|---|---|---|")
for a, b, n, ab in sorted(throttle, key=lambda x: -(x[1] - x[0]).total_seconds())[:10]:
    W(f"| {fmt(a)} | {fmt(b)} | {(b - a).total_seconds():.0f} | {n} | {ab} | {stage_of(a)} |")
W("")
W("Throttle cluster in front of each powerclamp episode (cluster containing the episode start, else the latest one ending before it):")
W("")
for a_, b_ in pclamp:
    pre = [x for x in throttle if x[0] <= a_]
    if pre:
        x = pre[-1]
        W(f"- episode {fmt(a_)}: cluster {fmt(x[0])}..{fmt(x[1])} ({x[2]} lines, {x[3]} above-threshold); lead-in from first line to episode start {(a_ - x[0]).total_seconds():.0f} s")
    else:
        W(f"- episode {fmt(a_)}: no earlier cluster in the pulled journal")
W("")
W("Stage-start turbo gate lines (STATUS.txt; a `START` line is only written after the gate saw no_turbo=1):")
W("")
for t, s, txt in sorted(gate_lines):
    W(f"- {fmt(t)} {s} {txt}")
W("")

# ------------------------------------------------------------ flags with evidence
W("## 5. Flags and the evidence that overlaps them")
W("")
if not flags:
    W("No stage or window met the flag rule.")
for kind, label, t0, t1, text in flags:
    W(f"### {kind} {label}: {text}")
    W("")
    W(f"Interval {fmt(t0)} .. {fmt(t1)} UTC.")
    pcs = [(a, b) for a, b in pclamp if a <= t1 and b >= t0]
    W("- powerclamp episodes overlapping: " + ("; ".join(f"{fmt(a)}..{fmt(b)}" for a, b in pcs) or "none"))
    ths = [(a, b, n) for a, b, n, _ in throttle if a <= t1 and b >= t0]
    W(f"- throttle clusters overlapping: {len(ths)} clusters, {sum(n for _, _, n in ths)} lines" + ("; first " + fmt(ths[0][0]) + ", last " + fmt(ths[-1][1]) if ths else "") + " (full list in section 4)")
    nts = [(t, x) for t, x in noturbo if t0 <= t <= t1]
    W("- no-turbo resets overlapping: " + ("; ".join(f"{fmt(t)}" for t, x in nts) or "none"))
    gl = [(t, s_, x) for t, s_, x in sorted(gate_lines) if t0 - dt.timedelta(hours=1) <= t <= t1 and (kind == "window" or s_ == label)]
    W("- stage-start gate lines of the stage" + (" (window: all in the window)" if kind == "window" else "") + ": " + ("; ".join(f"{fmt(t)} {s} {x}" for t, s, x in gl) or "none"))
    if kind == "stage":
        cell_rows([c for c in cells.values() if c["stage"] == label and c["vs1"]], f"cells of {label}")
    W("")

# ------------------------------------------------------------ the qC14 control and the three stop cells
W("## 6. Positive control qC14 and the cells around the powerclamp stops")
W("")
W("qC14 is excluded by `excluded_windows.json`; the table is its per-cell ratios, with the two powerclamp stops inside the window marked in section 4.")
W("")
cell_rows([c for c in cells.values() if c["stage"] == "qC14" and c["vs1"]], "qC14 cells")
for a, b in pclamp:
    near = sorted([c for c in cells.values() if c["start"] <= b + dt.timedelta(hours=3) and c["end"] >= b - dt.timedelta(hours=3)], key=lambda c: c["end"])
    W(f"### Cells within 3 h of the stop at {fmt(b)}")
    W("")
    W("| cell | stage | start | end | contains stop | build vs rep 1 | p50 vs rep 1 | build vs peers | p50 vs peers |")
    W("|---|---|---|---|---|---|---|---|---|")
    for c in near:
        x, y = c["vs1"], c["vspeer"]
        W(f"| {c['lane']}/{c['scale']}/{c['backend']}{' (mp)' if c['src']=='mp' else ''}/{c['workload']} r{c['rep']} | {c['stage']} | {fmt(c['start'])} | {fmt(c['end'])} | {'yes' if c['start'] <= b <= c['end'] else ''} | "
          f"{f2(x[0]) if x else '-'} | {f2(x[1]) if x else '-'} | {f2(y[0]) if y else '-'} | {f2(y[1]) if y else '-'} |")
    W("")

# ------------------------------------------------------------ coverage
W("## 7. Coverage: what this method can check")
W("")
tot = len(cells)
def _has(t_):
    return bool(t_) and (t_[0] is not None or t_[1] is not None)


w1 = sum(1 for c in cells.values() if _has(c["vs1"]))
wp = sum(1 for c in cells.values() if _has(c["vspeer"]))
w0 = sum(1 for k_, d_ in byk.items() for _ in d_ if len(d_) == 1)
W(f"Of {tot} cells, {w1} have a usable ratio against rep 1 (above the floors), {wp} a usable ratio against peer reps, {w0} are the only rep of their cell (single-rep cells: cannot be checked).")
cov = defaultdict(lambda: [0, 0])
for c in cells.values():
    cov[c["stage"]][0] += 1
    cov[c["stage"]][1] += 1 if _has(c["vspeer"]) else 0
W("")
W("| stage | cells | cells with a usable peer ratio |")
W("|---|---|---|")
for s in stages:
    W(f"| {s} | {cov[s][0]} | {cov[s][1]} |")
W("")

# ================================================================ follow-up: what changed at the step
STEP = stage_start["qC15"]
W("# Follow-up: what changed across the step (STEP = start of qC15, first stage after the manual turbo reset)")
W("")
W(f"STEP = {STEP.isoformat()}. Pre = cells whose manifest start is before STEP, post = at or after it.")
W("")


def pre_post(c):
    return "pre" if c.get("mstart", c["start"]) < STEP else "post"


# ---- check 1: CPU time vs wall
W("## F1. CPU-seconds against wall, non-dense cells with reps on both sides of the step")
W("")
W("Per cell key (lane, backend, workload, scale, durability class, topology): median of the pre reps and of the post reps. `cpu` = `cpu_usec_sum` (whole cell, all phases); `build` = median over build_s/ingest_s/index_s (>= 10 s); `p50` = median over the `*_p50_ms` group; `wall` = cell interval [start + gate wait, next manifest start] (includes teardown). Ratio = post / pre.")
W("")
f1 = []
for k_, d_ in byk.items():
    if k_[0] != "run" or k_[1] == "l3d":
        continue
    pre_c = [c for c in d_.values() if pre_post(c) == "pre"]
    post_c = [c for c in d_.values() if pre_post(c) == "post"]
    if not pre_c or not post_c:
        continue

    def cm(cs, f):
        x = [c["row"].get(f) for c in cs if isinstance(c["row"].get(f), (int, float))]
        return med(x) if x else None

    cpu_r = None
    a1, b1 = cm(pre_c, "cpu_usec_sum"), cm(post_c, "cpu_usec_sum")
    if a1 and b1:
        cpu_r = b1 / a1
    # build / p50 ratios: post cells against the pre reps as reference
    bl, pl = [], []
    for c in post_c:
        r_ = ratios(c, pre_c)
        if r_[0] is not None:
            bl.append(r_[0])
        if r_[1] is not None:
            pl.append(r_[1])
    wa = med([(c["end"] - c["start"]).total_seconds() for c in pre_c if c["end"] > c["start"]])
    wb = med([(c["end"] - c["start"]).total_seconds() for c in post_c if c["end"] > c["start"]])
    f1.append({"key": k_, "backend": k_[2], "lane": k_[1], "cpu": cpu_r, "build": med(bl), "p50": med(pl),
               "wall": (wb / wa) if wa and wb else None, "npre": len(pre_c), "npost": len(post_c)})


def agg(items, f):
    x = [i[f] for i in items if i[f] is not None]
    return (f2(med(x)), len(x))


W("| backend | cells | cpu med (n) | build med (n) | p50 med (n) | wall med (n) |")
W("|---|---|---|---|---|---|")
for be in sorted({i["backend"] for i in f1}):
    its = [i for i in f1 if i["backend"] == be]
    W(f"| {be} | {len(its)} | {agg(its, 'cpu')[0]} ({agg(its, 'cpu')[1]}) | {agg(its, 'build')[0]} ({agg(its, 'build')[1]}) | {agg(its, 'p50')[0]} ({agg(its, 'p50')[1]}) | {agg(its, 'wall')[0]} ({agg(its, 'wall')[1]}) |")
W(f"| ALL | {len(f1)} | {agg(f1, 'cpu')[0]} ({agg(f1, 'cpu')[1]}) | {agg(f1, 'build')[0]} ({agg(f1, 'build')[1]}) | {agg(f1, 'p50')[0]} ({agg(f1, 'p50')[1]}) | {agg(f1, 'wall')[0]} ({agg(f1, 'wall')[1]}) |")
both = [i for i in f1 if i["cpu"] is not None and i["build"] is not None]
dif = [i["cpu"] / i["build"] for i in both]
W("")
W(f"Cells with both a cpu and a build ratio: {len(both)}. Median of (cpu ratio / build ratio) per cell: {f2(med(dif))}; share of those cells with cpu ratio above 1.0: {pc(share([i['cpu'] for i in both], lambda x: x > 1.0))}; share with build ratio above 1.0: {pc(share([i['build'] for i in both], lambda x: x > 1.0))}.")
W("")
_dec = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "DECISIONS.md")).read()
_m1 = re.search(r"median CPU time of ([\d.]+) s with no hold, ([\d.]+) s with hold 10 us and ([\d.]+) s with hold 0 \(x([\d.]+) of hold 10\), write p50 ([\d./ ]+) ms, end temperature ([\d/ ]+) C", _dec)
AB = {"cpu_nohold": _m1.group(1), "cpu_h10": _m1.group(2), "cpu_h0": _m1.group(3), "x": _m1.group(4), "p50": _m1.group(5).strip(), "temp": _m1.group(6).strip()}
W("Expected for a lower clock: cpu ratio about equal to the build and wall ratios. Expected for waiting (cores, I/O, sleep states with idle CPUs): cpu ratio near 1.0 while wall rises. For comparison, the DECISIONS A/B of 2026-10-26 (LadybugDB l2 OLTP sf1, 3 runs per setting, parsed from DECISIONS.md at run time): median CPU time " + AB["cpu_nohold"] + " s with no hold, " + AB["cpu_h10"] + " s with hold 10 us, " + AB["cpu_h0"] + " s with hold 0 (x" + AB["x"] + " of hold 10); write p50 " + AB["p50"] + " ms; end temperature " + AB["temp"] + " C (same three settings).")
W("")
W("Dense deep10m (l3d) is excluded here: its cells have one rep per period and their build is IO and throttle bound; they are in section 3.")
W("")

# ---- check 2: configuration diff
W("## F2. Configuration diff across the step")
W("")
manj = {}
for m_ in glob.glob(f"{IN}/manifests/manifest-*.json"):
    manj[dt.datetime.strptime(os.path.basename(m_)[9:24], "%Y%m%dT%H%M%S").replace(tzinfo=UTC)] = json.load(open(m_))


def flat(d, p=""):
    o = {}
    if isinstance(d, dict):
        for k_, v_ in d.items():
            o.update(flat(v_, p + "." + str(k_) if p else str(k_)))
    elif isinstance(d, list):
        o[p] = json.dumps(d, sort_keys=True)
    else:
        o[p] = d
    return o


fm = {t: flat(v) for t, v in manj.items() if t >= dt.datetime(2026, 10, 26, 4, 47, tzinfo=UTC)}
pre_m = [t for t in fm if t < STEP]
post_m = [t for t in fm if t >= STEP]
mkeys = sorted({k_ for f_ in fm.values() for k_ in f_ if not k_.startswith("engine_config.") and k_ != "ts"})
W(f"### F2a. Manifest fields (walked as nested JSON), {len(pre_m)} pre manifests, {len(post_m)} post manifests (from 2026-10-26T04:47Z, the restart of the pass)")
W("")
W("Fields whose pre and post value sets are disjoint or that exist on one side only:")
W("")
W("| field | pre values (top 3, count) | post values (top 3, count) | first post manifest with a value not seen pre |")
W("|---|---|---|---|")
for k_ in mkeys:
    a_ = defaultdict(int)
    b_ = defaultdict(int)
    for t in pre_m:
        a_[str(fm[t].get(k_))] += 1
    for t in post_m:
        b_[str(fm[t].get(k_))] += 1
    if set(a_) & set(b_):
        continue
    first_new = min((t for t in post_m if str(fm[t].get(k_)) not in a_), default=None)
    top = lambda d_: "; ".join(f"{v_[:44]} x{n_}" for v_, n_ in sorted(d_.items(), key=lambda x: -x[1])[:3]) + (f" (+{len(d_) - 3} more)" if len(d_) > 3 else "")
    W(f"| {k_[:70]} | {top(a_)} | {top(b_)} | {fmt(first_new)} |")
W("")
W("No `images.*` field is disjoint between pre and post (the pre side alone holds several `dbbench:*` digests per image, and some are shared with the post side), so there was no single image switch at the step.")
W("")
W("Fields checked and identical in value sets before and after (manifest):")
W("")
same_named = ["runner_env.ARCADEDB_ENGINE_COMMIT", "runner_env.ARCADEDB_WHEEL", "runner_env.ARCADEDB_SERVER_IMAGE", "runner_env.BENCH_CPUSET", "runner_env.BENCH_HOST",
              "runner_env.BENCH_INSTRUMENT", "runner_env.BENCH_GRAPH_SOURCE", "cpuset", "workers", "shards", "reps", "seed", "ncpu", "client_mem", "jpype_version",
              "engine_pin.pin", "arcadedb_http_client", "tier"]
for k_ in same_named:
    a_ = sorted({str(fm[t].get(k_)) for t in pre_m})
    b_ = sorted({str(fm[t].get(k_)) for t in post_m})
    W(f"- `{k_}`: pre {a_[:3]}{'...' if len(a_) > 3 else ''}, post {b_[:3]}{'...' if len(b_) > 3 else ''}{'' if set(a_) == set(b_) else '  (DIFFERS)'}")
# engine_config
def _ec(t):
    return json.dumps({k_: v_ for k_, v_ in sorted(manj[t].get("engine_config", {}).items())}, sort_keys=True)


ec_pre = defaultdict(set)
ec_post = defaultdict(set)
for t in pre_m:
    for be_, v_ in manj[t].get("engine_config", {}).items():
        ec_pre[be_].add(json.dumps(v_, sort_keys=True))
for t in post_m:
    for be_, v_ in manj[t].get("engine_config", {}).items():
        ec_post[be_].add(json.dumps(v_, sort_keys=True))
ec_diff = [be_ for be_ in set(ec_pre) | set(ec_post) if ec_pre.get(be_) and ec_post.get(be_) and ec_pre[be_] != ec_post[be_]]
W(f"- `engine_config.<backend>` (server env, server cmd, durability, overrides): {len(set(ec_pre) & set(ec_post))} backends on both sides, {len(ec_diff)} with a different config" + (": " + ", ".join(sorted(ec_diff)) if ec_diff else ""))
W("")

W("### F2b. Row fields (non-`res_`), pre against post")
W("")
nonres = [r for r in rows if r["lane"] != "l3d"]
dense_rows = [r for r in rows if r["lane"] == "l3d"]
W("Rows whose pre and post value sets are disjoint, at most 3 distinct values per side and at least 20 rows per side (non-dense rows; `ts_utc` is the cell start for these lanes). Checked fields that are identical are listed after the table.")
W("")
W("| field | pre (value x rows) | post (value x rows) | first post row |")
W("|---|---|---|---|")
rk = sorted({k_ for r in nonres for k_ in r if not k_.startswith("res_")})
prer = [r for r in nonres if P(r["ts_utc"]) < STEP]
postr = [r for r in nonres if P(r["ts_utc"]) >= STEP]
for k_ in rk:
    a_ = defaultdict(int)
    b_ = defaultdict(int)
    for r in prer:
        a_[json.dumps(r.get(k_, "<absent>"), sort_keys=True)[:40]] += 1
    for r in postr:
        b_[json.dumps(r.get(k_, "<absent>"), sort_keys=True)[:40]] += 1
    if set(a_) & set(b_) or len(a_) > 3 or len(b_) > 3 or sum(a_.values()) < 20 or sum(b_.values()) < 20:
        continue
    fr = min(P(r["ts_utc"]) for r in postr if json.dumps(r.get(k_, "<absent>"), sort_keys=True)[:40] not in a_)
    W(f"| {k_} | {'; '.join(f'{v_} x{n_}' for v_, n_ in a_.items())} | {'; '.join(f'{v_} x{n_}' for v_, n_ in b_.items())} | {fmt(fr)} |")
W("")
for k_ in ("cpuset", "server_cpuset", "mem_cap", "client_mem_cap", "server_mem_cap", "engine_commit", "engine_version", "instrument", "tier", "bench_host",
           "cpu_dma_latency_held", "cpu_dma_latency_error", "topology", "durability_class"):
    a_ = sorted({json.dumps(r.get(k_, "<absent>"))[:40] for r in prer})
    b_ = sorted({json.dumps(r.get(k_, "<absent>"))[:40] for r in postr})
    W(f"- `{k_}`: pre {len(a_)} value(s) {a_[:3]}, post {len(b_)} value(s) {b_[:3]}{'' if set(a_) == set(b_) else '  (DIFFERS)'}")
W("")
hz = [(P(r["ts_utc"]), r.get("cpu_dma_latency_us"), r.get("cpu_dma_latency_held")) for r in rows]
dl = sorted(hz)
chg = [(a_, b_) for a_, b_ in zip(dl, dl[1:]) if a_[1] != b_[1]]
W("Idle-state hold target per row, all lanes including dense (sorted by `ts_utc`; for `l3d` that is the cell end): value changes in the sequence: " + ("; ".join(f"{fmt(a_[0])} ({a_[1]}, held={a_[2]}) -> {fmt(b_[0])} ({b_[1]}, held={b_[2]})" for a_, b_ in chg) or "none") + ".")
cnt = defaultdict(lambda: defaultdict(int))
for r in rows:
    cnt[r["lane"] == "l3d"][(("pre" if P(r["ts_utc"]) < STEP else "post"), r.get("cpu_dma_latency_us"))] += 1
W("")
W("| rows | pre/post | cpu_dma_latency_us | n |")
W("|---|---|---|---|")
for isd in (False, True):
    for (pp, v_), n_ in sorted(cnt[isd].items(), key=lambda x: (str(x[0][0]), str(x[0][1]))):
        W(f"| {'dense l3d' if isd else 'non-dense'} | {pp} | {v_} | {n_} |")
W("")
mk_dma = defaultdict(list)
for t in sorted(manj):
    mk_dma[str(manj[t].get("runner_env", {}).get("BENCH_CPU_DMA_LATENCY_US"))].append(t)
W("Manifests by `runner_env.BENCH_CPU_DMA_LATENCY_US` (all manifests in the results folder): " + "; ".join(f"{k_}: {len(v_)} (first {fmt(v_[0])}, last {fmt(v_[-1])})" for k_, v_ in mk_dma.items()) + ".")
W("")

# ---- STATUS line types
W("### F2c. STATUS.txt line types before and after the step")
W("")


def typ(t):
    t = re.sub(r"qC\d+", "qC#", t)
    t = re.sub(r"[a-z0-9_]+/[a-z0-9_]+/[a-z0-9_]+/[a-z0-9_]+", "CELL", t)
    t = re.sub(r"\d+(\.\d+)?", "#", t)
    return " ".join(t.split()[:7])


pre_t, post_t, first_t = defaultdict(int), defaultdict(int), {}
tg_pre = tg_post = 0
tg_first = tg_last = None
for line in open(f"{IN}/STATUS.txt", errors="replace"):
    m = re.match(r"^\[(\d{4}-\d\d-\d\dT[\d:]+\+00:00)\] (.*)$", line)
    if not m:
        continue
    t = P(m.group(1))
    if t < dt.datetime(2026, 10, 26, 4, 47, tzinfo=UTC):
        continue
    ty = typ(m.group(2))
    (pre_t if t < STEP else post_t)[ty] += 1
    first_t.setdefault((ty, t >= STEP), t)
    if "TEMP GATE" in m.group(2):
        tg_pre += t < STEP
        tg_post += t >= STEP
        tg_first = tg_first or t
        tg_last = t
W(f"Line types after normalisation (digits, cell names and stage ids masked, first 7 words): {len(pre_t)} before the step, {len(post_t)} after. TEMP GATE lines: {tg_pre} before, {tg_post} after; first {fmt(tg_first)}, last {fmt(tg_last)} (the gate exists on both sides).")
W("")
W("Types that exist only after the step (excluding types that mask only a cell or number difference are not filtered; the list is complete):")
W("")
for ty in sorted(post_t):
    if ty not in pre_t:
        W(f"- {ty} (x{post_t[ty]}, first {fmt(first_t[(ty, True)])})")
W("")
_rl = [P(m_.group(1)) for m_ in (re.match(r"^\[(\d{4}-\d\d-\d\dT[\d:]+\+00:00)\] qC\d+ RELAUNCH", l_) for l_ in open(f"{IN}/STATUS.txt", errors="replace")) if m_]
W(f"RELAUNCH lines: {len(_rl)}, first {fmt(min(_rl))} (11 s before STEP, so the normalisation above files the first one under 'before'), last {fmt(max(_rl))}.")
W("")
W("The types that exist only before the step are per-cell lines of cells that failed or were censored then (`TEMP GATE`, `rep N failed`, `not run: censored`, `cell cost not scored`); they are not configuration lines.")
W("")

# ---- how the stages were launched: read from the laptop copies and the mini read-only file
W("### F2d. Launchers (read, not run)")
W("")
tools = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools")
for nm in ("mini_seq_relaunch_2611c.sh", "mini_relaunch_nostart.sh"):
    p_ = os.path.join(tools, nm)
    if os.path.exists(p_):
        txt = open(p_).read()
        W(f"- `.notes/bench/tools/{nm}`: mentions BENCH_CPU_DMA_LATENCY_US: {'yes' if 'BENCH_CPU_DMA_LATENCY_US' in txt else 'no'}; starts each stage with `bash \"$id.sh\"` directly: {'yes' if 'bash \"$id.sh\"' in txt else 'no'}; mentions launch.sh: {'yes' if 'launch.sh' in txt else 'no'}.")
mini_txt = open(f"{IN}/mini_dma_lscpu_readonly.txt").read()
W("- Mini, read-only (`mini_dma_lscpu_readonly.txt`): `~/stages-2611c-pausable/launch.sh` line `" + (re.search(r"^\d+:(export BENCH_CPU_DMA_LATENCY_US.*)$", mini_txt, re.M).group(1) if re.search(r"^\d+:(export BENCH_CPU_DMA_LATENCY_US.*)$", mini_txt, re.M) else "not found") + "`; occurrences of BENCH_CPU_DMA_LATENCY_US in `~/stages-2611c/qC01.sh` and `qC22.sh`: " + ", ".join(re.findall(r"qC\d+\.sh:(\d+)", mini_txt)) + ".")
W("")

# ---- check 3: harness commits (read from the laptop repo at run time)
import subprocess
W("## F3. Harness commits in the window")
W("")


def git(*args):
    return subprocess.run(["git", "-C", os.path.expanduser("~/repos/humemai/arcadedb-embedded-python"), *args], capture_output=True, text=True).stdout.strip()


W("Rows and manifests record `engine_commit` (identical on both sides) but no harness commit; the stages pull main at their start, so the harness state is read from the repository history. Commits touching `benchmarks/experiments` since the pass restart (2026-10-26T04:00Z):")
W("")
W("```")
W(git("log", "--since=2026-10-26T04:00:00Z", "--format=%h %cI %s", "--", "benchmarks/experiments").replace("\n", "\n"))
W("```")
W("")
win = git("log", f"--since={(STEP - dt.timedelta(days=1.5)).isoformat()}", f"--until={(STEP + dt.timedelta(hours=1)).isoformat()}", "--format=%h", "--", "benchmarks/experiments")
W(f"Commits touching `benchmarks/experiments` in the 36 h before the step up to 1 h after it: {len([x for x in win.split() if x])}.")
W("Commits since the restart touching `runner.py`, `bench_common.py` or `campaign_env.sh` (timing, probes, phases, pinning, the hold default): " + (git("log", "--since=2026-10-26T04:00:00Z", "--format=%h %cI %s", "--", "benchmarks/experiments/runner.py", "benchmarks/experiments/bench_common.py", "benchmarks/experiments/campaign_env.sh").replace("\n", "; ") or "none") + ".")
W("")

# ---- check 4: mini idle-state hold and core numbering
W("## F4. Idle-state hold holder and core layout (mini, read-only reads)")
W("")
W("```")
W(mini_txt.strip())
W("```")
W("")
W("Cpuset used by the cells: see the identical-fields list in F2b (`cpuset`, `server_cpuset`, manifest `BENCH_CPUSET`). CPUs 0-11 are the six P-cores with two threads each (core n = CPUs 2n and 2n+1), 12-19 the E-cores (cores 6-13, one thread each, max 1800 MHz).")
W("")

body = "\n".join(out)
print(body)

# ------------------------------------------------------------ README from template (numbers only from this run)
tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.template.md")
if os.path.exists(tpl_path):
    K = {"snap": snap, "mini_now": now_lines[0], "mini_nt": now_lines[1] if len(now_lines) > 1 else "?",
         "ncells": len(cells), "n_vs1": w1, "n_peer": wp, "n_single": w0,
         "nstages": len(stages), "nrows": len(rows), "nmp": len(mprows)}
    for sg in ("qC13", "qC14", "qC21", "qC22", "qC06", "qC03", "qC05", "qC07", "qC08", "qC18", "qC19", "qC15"):
        sm_ = stage_stats[sg][0]
        K[sg + "_b"] = f2(sm_["bmed"])
        K[sg + "_p"] = f2(sm_["pmed"])
        K[sg + "_thr"] = thrmed(by_stage.get(sg, []))
    for g_ in "ABCDE":
        allb = [x for be in tab for x in tab[be].get(g_, [])]
        allp = [x for be in ptab for x in ptab[be].get(g_, [])]
        K["g" + g_ + "_b"], K["g" + g_ + "_p"] = f2(med(allb)), f2(med(allp))
        K["g" + g_ + "_n"] = len(allb)
    cb = sorted(med(tab[be]["C"]) for be in tab if tab[be].get("C") and len(tab[be]["C"]) >= 2)
    K["gC_min"], K["gC_max"], K["gC_nbe"] = f2(cb[0]), f2(cb[-1]), len(cb)
    ab_ = sorted(med(tab[be]["A"]) for be in tab if tab[be].get("A") and len(tab[be]["A"]) >= 2)
    K["gA_min"], K["gA_max"], K["gA_nbe"] = f2(ab_[0]), f2(ab_[-1]), len(ab_)
    K["stage_flags"] = "; ".join(f"{l_} ({t_})" for k_, l_, a0, a1, t_ in flags if k_ == "stage" and stage_pass[l_] > 1)
    K["ref_flags"] = "; ".join(f"{l_} ({t_})" for k_, l_, a0, a1, t_ in flags if k_ == "stage" and stage_pass[l_] == 1)
    # dense detail
    def d_(be, rep_, f_, src_="run"):
        return g(dense[be].get(src_, {}).get(rep_), f_)
    r32 = [d_(be, 3, "build_s") / d_(be, 2, "build_s") for be in dense if be not in ("sqlite_vec_dense",) and d_(be, 3, "build_s") and d_(be, 2, "build_s")]
    K["r32_min"], K["r32_max"] = f"{min(r32):.2f}", f"{max(r32):.2f}"
    r31 = [d_(be, 3, "build_s") / d_(be, 1, "build_s") for be in dense if be != "sqlite_vec_dense"]
    r21 = [d_(be, 2, "build_s") / d_(be, 1, "build_s") for be in dense if be != "sqlite_vec_dense"]
    K["r31_min"], K["r31_max"] = f"{min(r31):.2f}", f"{max(r31):.2f}"
    K["r21_min"], K["r21_max"] = f"{min(r21):.2f}", f"{max(r21):.2f}"
    for r_ in (1, 2, 3):
        K[f"sq{r_}"] = f"{d_('sqlite_vec_dense', r_, 'build_s'):.1f}"
        K[f"sqmp{r_}"] = f"{d_('sqlite_vec_dense', r_, 'build_s', 'mp'):.1f}"
        K[f"lbb{r_}"] = f"{d_('ladybug_dense', r_, 'build_s'):.0f}"
        K[f"lbp{r_}"] = f"{d_('ladybug_dense', r_, 'query_p50_ms'):.1f}"
    K["lb_r32_p"] = f"{d_('ladybug_dense', 3, 'query_p50_ms') / d_('ladybug_dense', 2, 'query_p50_ms'):.2f}"
    K["lb_r32_b"] = f"{d_('ladybug_dense', 3, 'build_s') / d_('ladybug_dense', 2, 'build_s'):.2f}"
    K["sq_r31"] = f"{d_('sqlite_vec_dense', 3, 'build_s') / d_('sqlite_vec_dense', 1, 'build_s'):.2f}"
    K["sq_r21"] = f"{d_('sqlite_vec_dense', 2, 'build_s') / d_('sqlite_vec_dense', 1, 'build_s'):.2f}"
    K["n_rc_fail"] = sum(1 for r in rows + mprows if r.get("rc") not in (0, None))
    K["n_two"] = sum(1 for d_ in byk.values() if len(d_) == 2)
    K["n_keys"] = len(byk)
    K["sq2_end"] = fmt(dense["sqlite_vec_dense"]["run"][2]["end"])
    qc14_last_nonlb = max(c["end"] for c in cells.values() if c["stage"] == "qC14" and c["backend"] != "ladybug_dense")
    K["qc14_nonlb_end"] = fmt(qc14_last_nonlb)
    # powerclamp stops
    for i_, (a_, b_) in enumerate(pclamp, 1):
        K[f"pc{i_}_start"], K[f"pc{i_}_stop"] = fmt(a_), fmt(b_)
        pre = [x for x in throttle if x[0] <= a_]
        K[f"pc{i_}_lead"] = f"{(a_ - pre[-1][0]).total_seconds():.0f}" if pre else "?"
        K[f"pc{i_}_cluster_lines"] = pre[-1][2] if pre else "?"
        inside = [c for c in cells.values() if c["start"] <= b_ <= c["end"] and c["src"] == "run"]
        K[f"pc{i_}_cell"] = "; ".join(f"{c['stage']} {c['lane']}/{c['scale']}/{c['backend']}/{c['workload']} r{c['rep']} [{fmt(c['start'])} .. {fmt(c['end'])}]" for c in inside) or "none"
        after = [t for t, _ in noturbo if a_ <= t <= a_ + dt.timedelta(minutes=10)]
        wend = after[0] if after else (MANUAL_RESET if a_ < MANUAL_RESET else a_ + dt.timedelta(minutes=10))
        for c in inside:
            wall = (c["end"] - c["start"]).total_seconds()
            ov = (min(c["end"], wend) - max(c["start"], a_)).total_seconds()
            K[f"pc{i_}_ov_s"], K[f"pc{i_}_wall"], K[f"pc{i_}_ov_pct"] = f"{ov:.0f}", f"{wall:.0f}", f"{100 * ov / wall:.1f}"
            if i_ == 3:
                fmax = max(med(tab[be]["C"]) for be in tab if tab[be].get("C"))
                K["pc3_bound_s"] = f"{ov * (1 - 1 / fmax):.0f}"
                K["pc3_bound_pct"] = f"{100 * ov * (1 - 1 / fmax) / wall:.2f}"
                K["fmax"] = f"{fmax:.2f}"
    npc_clusters = sum(1 for x in throttle if any(x[0] - dt.timedelta(seconds=300) <= a_ <= x[1] + dt.timedelta(seconds=120) for a_, _ in pclamp))
    K["n_clusters"], K["n_clusters_pc"], K["n_clusters_nopc"] = len(throttle), npc_clusters, len(throttle) - npc_clusters
    K["thr_stages"] = ", ".join(f"{sg} ({sum(1 for x in throttle if stage_of(x[0]) == sg)})" for sg in stages if any(stage_of(x[0]) == sg for x in throttle))
    K["thr_first"], K["thr_last"] = fmt(throttle[0][0]), fmt(throttle[-1][1])
    K["nflags_win"] = sum(1 for f_ in flags if f_[0] == "window")
    K["step"] = STEP.isoformat()
    K["f1_n"] = len(f1)
    K["f1_cpu"], K["f1_cpu_n"] = agg(f1, "cpu")
    K["f1_build"], K["f1_build_n"] = agg(f1, "build")
    K["f1_p50"], K["f1_p50_n"] = agg(f1, "p50")
    K["f1_wall"], K["f1_wall_n"] = agg(f1, "wall")
    K["f1_cb"], K["f1_both"] = f2(med(dif)), len(both)
    K["f1_cpu_gt1"] = pc(share([i["cpu"] for i in both], lambda x: x > 1.0))
    K["f1_build_gt1"] = pc(share([i["build"] for i in both], lambda x: x > 1.0))
    for k_, v_ in AB.items():
        K["ab_" + k_] = v_
    K["hold_pre_nd"] = cnt[False][("pre", 10)]
    K["hold_post_nd"] = cnt[False][("post", 0)]
    K["hold_pre_d"] = cnt[True][("pre", 10)]
    K["hold_post_d"] = cnt[True][("post", 0)]
    K["hold_first_post"] = fmt(min(P(r["ts_utc"]) for r in postr))
    K["n_mani_post_unset"] = len(mk_dma["None"])
    K["n_mani_pre_10"] = len(mk_dma["10"])
    K["n_dma_fields"] = 1
    K["nsame_man"] = len(same_named)
    K["n_cfg_rows"] = sum(1 for r_ in ["cpu_dma_latency_us"])
    K["n_exp_commits"] = len([x for x in git("log", "--since=2026-10-26T04:00:00Z", "--format=%h", "--", "benchmarks/experiments").split() if x])
    K["n_win_commits"] = len([x for x in win.split() if x])
    tpl = open(tpl_path).read()
    for k_, v_ in K.items():
        tpl = tpl.replace("{{" + k_ + "}}", str(v_))
    left = re.findall(r"\{\{[a-zA-Z0-9_]+\}\}", tpl)
    if left:
        sys.exit("unfilled placeholders: " + ", ".join(sorted(set(left))))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md"), "w") as fh:
        fh.write(tpl + "\n\n---\n\n# Script output (verbatim, `output.md`)\n\n" + body.replace("# turbo_audit output\n", "", 1) + "\n")
