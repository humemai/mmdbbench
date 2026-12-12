"""Evidence for PREREG-pass-2.md (#282): tables computed from the rows of the first small-size table-lane study.

Reads `rows.jsonl` of that study (the `par/work` folder of the result copy holds the solo, anchor, drift and parallel rows together) and prints
Markdown. Nothing is timed and nothing is written outside stdout. Run: `uv run --no-project --with numpy python table_evidence_pass_2.py ROWS.jsonl`.
Every figure in the registration's PR body and in `evidence-pass-2.md` is a line of this output.
"""

import collections
import json
import math
import os
import statistics
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402

FILLER_GAP_S = (
    0.010  # what the fix of #280 leaves of a gap between two fillers (5 ms poll plus the fork), a conservative figure
)


def load(path):
    return [json.loads(ln) for ln in open(path, encoding="utf-8") if ln.strip()]


def family(r):
    return f"{r['backend']} {'OLAP' if r['lane'] == 'table_olap' else 'OLTP'}"


def md(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def med(x):
    x = [v for v in x if v is not None]
    return statistics.median(x) if x else None


def f2(x):
    return "n/a" if x is None else f"{x:.2f}"


def f3(x):
    return "n/a" if x is None else f"{x:.3f}"


# ---------------------------------------------------------------- 1. the baseline of a parallel cell


def baseline(rows, v):
    out = ["## 1. Baseline of a parallel cell: solo on 12 cpus, or the cell alone on the same 6 cpus\n"]
    fams = collections.defaultdict(list)
    for cid, c in v["cells"].items():
        b, ln_, *_ = cid.split("/")
        fams[f"{b} {'OLAP' if ln_ == 'table_olap' else 'OLTP'}"].append(c)
    body = []
    for fam in sorted(fams):
        cs = fams[fam]
        body.append(
            [
                fam,
                len(cs),
                f2(med(c["anchor_over_solo"] for c in cs)),
                f2(med(c["pair_over_anchor"] for c in cs)),
                f2(med(c["ratio"] for c in cs)),
            ]
        )
    out.append(
        md(
            [
                "family",
                "cells",
                "anchor over solo (6 cpus alone vs 12 cpus)",
                "pair over anchor (the neighbour)",
                "pair over solo (the registered verdict ratio)",
            ],
            body,
        )
    )
    # noise of ONE anchor run: spread over cells of log(anchor / solo mean) in families whose figure does not depend on the cpu count
    solo = analyze.by_cell(analyze.valid(rows, "solo"))
    anc = analyze.by_cell(analyze.valid(rows, "anchor"))
    spread = []
    for fam in ("sqlite OLAP", "postgresql OLAP", "sqlite OLTP", "postgresql OLTP"):
        lr, ss = [], []
        for cid, rs in solo.items():
            if family(rs[0]) != fam or cid not in anc:
                continue
            ix = [core.run_index(r["metrics"]) for r in rs]
            ix = [x for x in ix if x is not None]
            a = core.run_index(anc[cid][0]["metrics"])
            if len(ix) > 1 and a is not None:
                lr.append(a - statistics.mean(ix))
                ss.append(statistics.stdev(ix))
        spread.append(
            [
                fam,
                len(lr),
                f3(statistics.stdev(lr)),
                f3(statistics.median(ss)),
                f3(statistics.median(ss) * math.sqrt(1 + 1 / 5)),
            ]
        )
    out.append(
        "\nSpread of one anchor run against the solo mean, over cells, in the families that do not depend on the cpu count (log scale). If one anchor were as steady as a solo run, the first number would be near the last:\n"
    )
    out.append(
        md(
            [
                "family",
                "cells",
                "sd over cells of log(anchor / solo mean)",
                "median solo sd of one run",
                "expected for one run against a mean of 5",
            ],
            spread,
        )
    )
    wall = sum(r["t1"] - r["t0"] for r in rows if r.get("mode") == "anchor" and r.get("valid"))
    n_anchor = sum(1 for r in rows if r.get("mode") == "anchor" and r.get("valid"))
    par = [r for r in rows if r.get("mode") == "parallel"]
    span = max(r["t1"] for r in par if r.get("t1")) - min(r["t0"] for r in par)
    out.append(
        f"\nCost: the {n_anchor} anchor runs took {wall / 60:.0f} min of process time together; five anchors per cell would take about {5 * wall / 60:.0f} min. The parallel pass (pairs, fillers, anchors) spanned {span / 60:.0f} min.\n"
    )
    return "\n".join(out)


# ---------------------------------------------------------------- 2. the A/A control


def aa_sim(solo, cells, n_sim=1500, boot=1000, seed=7):
    """Rate at which the registered rule calls a control unclean when nothing drifts: one run of each cell, taken from its solo runs, is
    compared with the mean index of the other four. `cells` are cell ids."""
    rng = np.random.default_rng(seed)
    data = []
    for cid in cells:
        ix = np.array([x for x in (core.run_index(r["metrics"]) for r in solo[cid]) if x is not None])
        if len(ix) >= 3:
            data.append(ix)
    if not data:
        return None
    bad = 0
    for _ in range(n_sim):
        ratios = []
        for ix in data:
            k = rng.integers(len(ix))
            ratios.append(math.exp(ix[k] - np.delete(ix, k).mean()))
        r = np.array(ratios)
        meds = np.median(r[rng.integers(0, len(r), (boot, len(r)))], axis=1)
        lo, hi = np.percentile(meds, [2.5, 97.5])
        if not ((lo <= 1.0 <= hi) or (lo >= 1 - core.AA_BAND and hi <= 1 + core.AA_BAND)):
            bad += 1
    return bad / n_sim


def drift(rows, v):
    out = ["## 2. The A/A control over every engine\n"]
    solo = analyze.by_cell(analyze.valid(rows, "solo"))
    drift_rows = analyze.valid(rows, "drift")
    used = sorted({core.cell_id(r) for r in drift_rows})
    out.append(
        f"The first pass used {len(used)} cells, {len({c.split('/')[0] for c in used})} engine(s): "
        + ", ".join(sorted({c.split("/")[0] for c in used}))
        + ". Median solo run time of those cells (ms): "
        + f"{med([med([r['metrics'].get('median_ms') for r in solo[c]]) for c in used]):.1f}.\n"
    )
    # drift inside the solo pass: repetition-major, so repetition k is a window of time
    reps = collections.defaultdict(lambda: collections.defaultdict(list))
    for cid, rs in solo.items():
        ix = {r["rep"]: core.run_index(r["metrics"]) for r in rs if core.run_index(r["metrics"]) is not None}
        if len(ix) < 4:
            continue
        m = statistics.mean(ix.values())
        for k, x in ix.items():
            reps[family(rs[0])][k].append(math.exp(x - m))
    body = [[fam] + [f3(med(reps[fam][k])) for k in range(1, 6)] for fam in sorted(reps)]
    out.append(
        "Drift inside the solo pass (it ran repetition-major, one repetition about 15 min): median over cells of run index of repetition k over the cell's mean:\n"
    )
    out.append(md(["family", "rep 1", "rep 2", "rep 3", "rep 4", "rep 5"], body))
    # candidate sets
    strata = collections.defaultdict(list)
    for cid, rs in solo.items():
        if len(rs) < 5:
            continue
        w = med([r.get("wall_s") for r in rs])
        ix = [core.run_index(r["metrics"]) for r in rs]
        s = statistics.stdev([x for x in ix if x is not None])
        strata[family(rs[0])].append((cid, w, s))

    def pick(k, min_wall, near=None):
        sel = []
        for fam, cs in sorted(strata.items()):
            ok = [c for c in cs if c[1] >= min_wall] or cs
            key = (lambda c: (abs(math.log(c[1] / near)), c[0])) if near else (lambda c: (c[2], c[0]))
            sel += [c[0] for c in sorted(ok, key=key)[:k]]
        return sel

    designs = [("first pass: the ten shortest cells (as run)", used)]
    for k in (1, 2, 3):
        designs.append(
            (
                f"{k} steadiest cell(s) per engine and lane (8 strata), run time of at least 0.5 s where the stratum has it",
                pick(k, 0.5),
            )
        )
    designs.append(
        (
            "2 cells per engine and lane (8 strata) whose solo wall time is nearest 1 s (chosen without looking at the spread)",
            pick(2, 0.0, near=1.0),
        )
    )
    body = []
    for name, cs in designs:
        cs = [c for c in cs if c in solo]
        wall = sum(med([r.get("wall_s") for r in solo[c]]) for c in cs)
        body.append([name, len(cs), len({c.split("/")[0] for c in cs}), f3(aa_sim(solo, cs)), f"{wall:.0f}"])
    out.append(
        "\nFalse alarm rate of the registered rule when nothing drifts (1500 simulated checks per design; a check is one run of each cell drawn from its 5 solo runs against the mean of the other 4; bootstrap of 1000 resamples here, 10000 in the study):\n"
    )
    out.append(
        md(
            [
                "design",
                "cells",
                "engines",
                "share of checks called unclean",
                "seconds of one check (sum of solo wall times)",
            ],
            body,
        )
    )
    out.append(
        "\nThe designs that pick the steadiest cells choose on the same five runs that the simulation draws from, so their rates are optimistic; the nearest-1-s design does not look at the spread. Cells of the nearest-1-s design: "
        + ", ".join(f"`{c}`" for c in pick(2, 0.0, near=1.0))
        + "\n"
    )
    return "\n".join(out)


# ---------------------------------------------------------------- 3. the OLTP bound


def oltp(rows, v):
    out = ["## 3. The OLTP bound at n=5\n"]
    solo = analyze.by_cell(analyze.valid(rows, "solo"))
    par = analyze.by_cell([r for r in analyze.valid(rows, "parallel") if r.get("role") == "data"])
    oltp_ids = [c for c in solo if "/table_oltp/" in c]

    def decide(metric_keep):
        """bounds() over modified copies of the solo runs: keep only the metrics in `metric_keep` (None keeps all)."""
        fam = {}
        for cid, rs in solo.items():
            cp = []
            for r in rs:
                m = {
                    k: x
                    for k, x in r["metrics"].items()
                    if metric_keep is None or k in metric_keep or len(r["metrics"]) == 1 or "oltp" not in cid
                }
                cp.append(dict(r, metrics=m))
            fam[cid] = {"family": rs[0]["lane"] + "/" + rs[0]["backend"], "solo": cp}
        return core.bounds(fam)

    variants = [
        ("current: mean of log median latency and log throughput", None),
        ("median latency only (cells with two metrics)", {"median_ms"}),
        ("throughput only (cells with two metrics)", {"ops_per_s"}),
    ]
    body = []
    for name, keep in variants:
        b = decide(keep)
        cnt = collections.Counter()
        for cid in oltp_ids:
            if b.get(cid) is None:
                continue
            cnt[(cid.split("/")[0], b[cid]["index"] > core.BOUND_MAX)] += 1
        row = [name]
        for e in ("sqlite", "duckdb", "postgresql", "arcadedb_embedded"):
            nd, tot = cnt[(e, True)], cnt[(e, True)] + cnt[(e, False)]
            row.append(f"{nd} of {tot}")
        row.append(f"{sum(x for (e, t), x in cnt.items() if t)} of {sum(cnt.values())}")
        body.append(row)
    out.append(
        "OLTP cells that are NOT-DECIDABLE (bound above 10 percent) under each index, same rule otherwise (`bounds()` of the harness on the first pass's solo runs):\n"
    )
    out.append(md(["index", "SQLite", "DuckDB", "PostgreSQL", "ArcadeDB", "all OLTP"], body))
    # the sd of each metric
    sd_rows = []
    for e in ("sqlite", "duckdb", "postgresql", "arcadedb_embedded"):
        a, b_ = [], []
        for cid in oltp_ids:
            if not cid.startswith(e):
                continue
            ser = core.metric_series(solo[cid])
            if "median_ms" in ser and "ops_per_s" in ser and len(ser["median_ms"]) > 1:
                a.append(statistics.stdev(ser["median_ms"]))
                b_.append(statistics.stdev(ser["ops_per_s"]))
        sd_rows.append([e, len(a), f3(med(a)), f3(med(b_))])
    out.append("\nSolo sd of the log of each metric over the 5 runs (median over cells that carry both):\n")
    out.append(md(["engine", "cells", "median latency", "throughput"], sd_rows))
    # does throughput carry the neighbour's effect that the latency does not?
    body = []
    for e in ("sqlite", "duckdb", "postgresql", "arcadedb_embedded"):
        rl, rt, sl, st = [], [], [], []
        for cid in oltp_ids:
            if not cid.startswith(e) or cid not in par:
                continue
            ss, ps = core.metric_series(solo[cid]), core.metric_series(par[cid])
            if (
                "median_ms" in ss
                and "ops_per_s" in ss
                and "median_ms" in ps
                and "ops_per_s" in ps
                and len(ss["median_ms"]) > 1
            ):
                dl = statistics.mean(ps["median_ms"]) - statistics.mean(ss["median_ms"])
                dt = statistics.mean(ps["ops_per_s"]) - statistics.mean(ss["ops_per_s"])
                rl.append(math.exp(dl))
                rt.append(math.exp(dt))
                sl.append(abs(dl) / statistics.stdev(ss["median_ms"]))
                st.append(abs(dt) / statistics.stdev(ss["ops_per_s"]))
        body.append([e, len(rl), f2(med(rl)), f2(med(rt)), f2(med(sl)), f2(med(st))])
    out.append(
        "\nWhat the parallel runs did to each metric (pair over solo, above 1 is slower; and the size of that shift in solo standard deviations of the metric, median over cells):\n"
    )
    out.append(
        md(
            ["engine", "cells", "latency ratio", "throughput ratio", "latency shift in sd", "throughput shift in sd"],
            body,
        )
    )
    # n needed for a decidable cell: 95 percent interval of the ratio of two means of n runs, half-width at most ln(1.1)
    h = math.log(1.1)
    tq = {5: 2.306, 10: 2.101, 20: 2.024, 40: 1.99}
    need, cost = collections.defaultdict(list), collections.defaultdict(float)
    for cid in oltp_ids:
        if cid not in par:
            continue
        si = [x for x in (core.run_index(r["metrics"]) for r in solo[cid]) if x is not None]
        pi = [x for x in (core.run_index(r["metrics"]) for r in par[cid]) if x is not None]
        if len(si) < 2 or len(pi) < 2:
            continue
        sp = math.sqrt((statistics.variance(si) + statistics.variance(pi)) / 2)
        n = 2
        while n < 200 and tq.get(min(tq, key=lambda k: abs(k - n)), 1.96) * sp * math.sqrt(2 / n) > h:
            n += 1
        need[cid.split("/")[0]].append(n)
        cost[cid.split("/")[0]] += med([r.get("wall_s") for r in solo[cid]])
    body = []
    for e in ("sqlite", "duckdb", "postgresql", "arcadedb_embedded"):
        ns = sorted(need[e])
        if not ns:
            continue
        body.append(
            [
                e,
                len(ns),
                f"{sum(1 for n in ns if n <= 5)}",
                f"{sum(1 for n in ns if 5 < n <= 10)}",
                f"{sum(1 for n in ns if 10 < n <= 20)}",
                f"{sum(1 for n in ns if n > 20)}",
                ns[len(ns) // 2],
                f"{cost[e] / 60:.1f}",
            ]
        )
    out.append(
        "\nRuns per side needed so that the 95 percent interval of a cell's ratio (index, Welch-type half-width, sd pooled from its solo and parallel runs) is within plus or minus 10 percent, per OLTP cell (t quantiles 2.306 / 2.101 / 2.024 for 5 / 10 / 20 runs):\n"
    )
    out.append(
        md(
            [
                "engine",
                "cells",
                "n <= 5",
                "6 to 10",
                "11 to 20",
                "over 20",
                "median n",
                "minutes for one run of each cell (solo wall times)",
            ],
            body,
        )
    )
    allns = [n for e in need for n in need[e]]
    out.append(
        f"\nOver all engines, cells decided at n=5: {sum(1 for n in allns if n <= 5)} of {len(allns)}; at n=10: {sum(1 for n in allns if n <= 10)}; at n=20: {sum(1 for n in allns if n <= 20)}.\n"
    )
    # the cells with one metric (RF cells): how many remain
    one = [c for c in oltp_ids if all(len(r["metrics"]) == 1 for r in solo[c])]
    b0 = decide(None)
    out.append(
        f"\nCells with one metric (`point_read` has median latency and throughput in its rows too; `tpch_rf1` and `tpch_rf2` have `total_s` only): {len(one)} of {len(oltp_ids)} OLTP cells; of those {sum(1 for c in one if b0.get(c) and b0[c]['index'] > core.BOUND_MAX)} are NOT-DECIDABLE under the current rule. The bound uses the sd of ONE run, so more runs per cell do not lower it; they only steady the estimate of that sd.\n"
    )
    return "\n".join(out)


# ---------------------------------------------------------------- 4. the cells with 3 or 4 valid runs


def short_cells(rows, v):
    out = ["## 4. The cells with fewer than 5 valid parallel runs, and what the fix of #280 does to them\n"]
    par = [r for r in rows if r.get("mode") == "parallel" and r.get("t1")]
    data = [r for r in par if r["role"] == "data"]
    dropped = [r for r in data if r.get("invalid_reason") == "neighbour present less than 90 percent of the run"]

    def coverage(r, gap_cap=None):
        a, b = r.get("exec_t0", r["t0"]), r.get("exec_t1", r["t1"])
        other = sorted(
            (o["t0"], o["t1"])
            for o in par
            if o["cpus"] != r["cpus"] and o["t1"] > a and o["t0"] < b + 0.5 and o["run_id"] != r["run_id"]
        )  # 0.5 s past the end: a run whose start the fix pulls into the window
        cur, covered, prev_end = a, 0.0, None
        for s, e in other:
            if gap_cap is not None and prev_end is not None and s > prev_end:
                s = max(prev_end, s - max(0.0, (s - prev_end) - gap_cap))
            s2, e2 = max(s, cur), min(e, b)
            if e2 > s2:
                covered += e2 - s2
                cur = e2
            prev_end = e if prev_end is None else max(prev_end, e)
        return covered / max(b - a, 1e-9)

    now = [coverage(r) for r in dropped]
    after = [coverage(r, FILLER_GAP_S) for r in dropped]
    out.append(
        f"Dropped parallel data runs for neighbour presence: {len(dropped)}. Coverage as measured: median {med(now):.2f}, range {min(now):.2f} to {max(now):.2f}. With every gap between two neighbour runs cut to {FILLER_GAP_S * 1000:.0f} ms at most: median {med(after):.3f}; {sum(1 for x in after if x >= core.OVERLAP_MIN)} of {len(dropped)} would have been kept (coverage at least {core.OVERLAP_MIN}).\n"
    )
    gaps = []
    for s in ("A", "B"):
        fl = sorted((r["t0"], r["t1"]) for r in par if r["role"] == "filler" and r.get("slot") == s)
        gaps += [b[0] - a[1] for a, b in zip(fl, fl[1:]) if 0 <= b[0] - a[1] < 1.0]
    out.append(
        f"Gaps between two consecutive fillers of the first pass: {len(gaps)}, median {med(gaps) * 1000:.0f} ms.\n"
    )
    # per cell valid counts
    cnt = collections.Counter(core.cell_id(r) for r in data if r["valid"])
    short = {c: n for c, n in cnt.items() if n < 5}
    groups = collections.defaultdict(list)
    for r in data:
        groups[(core.cell_id(r), r.get("round"))].append(r)
    recovered = collections.Counter()
    for (cid, rnd), rs in groups.items():
        if (
            cid in short
            and not any(r["valid"] for r in rs)
            and any(
                coverage(r, FILLER_GAP_S) >= core.OVERLAP_MIN
                and r.get("invalid_reason") == "neighbour present less than 90 percent of the run"
                for r in rs
            )
        ):
            recovered[cid] += 1
    fixed = sum(1 for c, n in short.items() if n + recovered[c] >= 5)
    by_fam = collections.Counter()
    for c, n in short.items():
        by_fam[(c.split("/")[0], c.split("/")[1], n)] += 1
    body = [[e, "OLAP" if ln_ == "table_olap" else "OLTP", n, k] for (e, ln_, n), k in sorted(by_fam.items())]
    out.append(
        f"Cells with fewer than 5 valid parallel data runs: {len(short)}. Of them {fixed} would have 5 under the fix (every round that ended invalid only for presence and whose coverage would reach {core.OVERLAP_MIN}).\n"
    )
    out.append(md(["engine", "lane", "valid runs", "cells"], body))
    left = [c for c in short if short[c] + recovered[c] < 5]
    for c in left:
        for r in data:
            if core.cell_id(r) == c and not r["valid"]:
                out.append(
                    f"\n`{c}` dropped run: timed section {1000 * (r.get('exec_t1', r['t1']) - r.get('exec_t0', r['t0'])):.0f} ms, coverage {coverage(r):.2f} measured, {coverage(r, FILLER_GAP_S):.2f} with gaps of at most {FILLER_GAP_S * 1000:.0f} ms, neighbour `{r.get('neighbour')}`\n"
                )
    if left:
        reasons = collections.Counter(
            r.get("invalid_reason") for c in left for r in data if core.cell_id(r) == c and not r["valid"]
        )
        out.append(
            "\nCells still short after the fix: "
            + ", ".join(f"`{c}` ({short[c]}+{recovered[c]})" for c in sorted(left))
            + "; their invalid reasons: "
            + "; ".join(f"{k} x{n}" for k, n in reasons.most_common())
            + "\n"
        )
    return "\n".join(out)


# ---------------------------------------------------------------- 5. what the solo rows hold


def reuse(rows, v):
    out = ["## 5. What the first pass leaves for reuse\n"]
    solo = analyze.by_cell(analyze.valid(rows, "solo"))
    c = collections.Counter(len(rs) for rs in solo.values())
    out.append(
        f"Cells with solo rows: {len(solo)}; valid solo runs {sum(len(r) for r in solo.values())}; cells by number of valid solo runs: "
        + ", ".join(f"{n} runs: {k}" for n, k in sorted(c.items()))
        + ".\n"
    )
    static = [r for r in rows if r.get("mode") == "static" and r.get("outcome") in ("wrong", "cannot express", "error")]
    out.append(
        "Cells without a figure (static rows): "
        + ", ".join(
            f"{k[0]} {k[1]}: {n}"
            for k, n in sorted(collections.Counter((r["backend"], r["outcome"]) for r in static).items())
        )
        + ". Of the `wrong` ones: "
        + ", ".join(f"{r['backend']} {r['workload']}" for r in static if r["outcome"] == "wrong")
        + ".\n"
    )
    st = sorted(r["t0"] for r in rows if r.get("mode") == "solo")
    out.append(f"Solo runs took {(max(r['t1'] for r in rows if r.get('mode') == 'solo') - st[0]) / 60:.0f} min wall.\n")
    return "\n".join(out)


# ---------------------------------------------------------------- 6. cost of the second pass


def cost(rows, v):
    out = ["## 6. Time the second pass takes (projected from the first pass)\n"]
    solo = analyze.by_cell(analyze.valid(rows, "solo"))
    tot = collections.defaultdict(float)
    for cid, rs in solo.items():
        tot["olap" if "/table_olap/" in cid else "oltp"] += med([r["t1"] - r["t0"] for r in rs])
    par = [r for r in rows if r.get("mode") == "parallel" and r.get("t1")]
    anc = [r for r in rows if r.get("mode") == "anchor" and r.get("t1")]
    t_pair = (
        max(r["t1"] for r in par) - min(r["t0"] for r in par) - sum(r["t1"] - r["t0"] for r in anc)
    )  # span of the pass without the anchors that ran after it
    t_anc = sum(r["t1"] - r["t0"] for r in anc)
    model_pair = 5 * (tot["olap"] + tot["oltp"]) / 2
    f = t_pair / model_pair
    out.append(
        f"One run of every OLAP cell takes {tot['olap'] / 60:.1f} min and of every OLTP cell {tot['oltp'] / 60:.1f} min (medians of process time of the solo runs, summed). The first pass's pair phase (5 runs per cell, two at once) took {t_pair / 60:.0f} min against {model_pair / 60:.0f} min from that sum, a factor {f:.2f}; its 116 anchors took {t_anc / 60:.0f} min (alone, one at a time).\n"
    )
    body = []
    for name, n_olap, n_oltp in (("5 and 5", 5, 5), ("5 and 10", 5, 10), ("5 and 20", 5, 20)):
        pairs = f * (n_olap * tot["olap"] + n_oltp * tot["oltp"]) / 2
        anchors = n_olap * tot["olap"] + n_oltp * tot["oltp"]
        body.append([name, f"{pairs / 60:.0f}", f"{anchors / 60:.0f}", f"{(pairs + anchors) / 60:.0f}"])
    out.append(
        md(["runs per cell, OLAP and OLTP", "pair phase (min)", "anchors, same n (min)", "together (min)"], body)
    )
    out.append(
        "\nNot included: the three q17 cells (their solo column and their parallel runs) and the drift checks.\n"
    )
    return "\n".join(out)


def first_pass_cells(rows):
    """The first pass's ratios per cell, computed here so that the evidence does not depend on how `analyze.verdicts` reads a pass (it reads the second one):
    anchor over solo, pair over anchor and pair over solo, from the mean run index of each mode."""
    out = {}
    modes = {
        m: analyze.by_cell(
            analyze.valid(rows, m)
            if m != "parallel"
            else [r for r in analyze.valid(rows, m) if r.get("role") == "data"]
        )
        for m in ("solo", "anchor", "parallel")
    }
    for cid, rs in modes["solo"].items():

        def mean_ix(mode):
            ix = [x for x in (core.run_index(r["metrics"]) for r in modes[mode].get(cid, [])) if x is not None]
            return statistics.mean(ix) if ix else None

        s_, a_, p_ = mean_ix("solo"), mean_ix("anchor"), mean_ix("parallel")
        out[cid] = {
            "anchor_over_solo": None if None in (s_, a_) else math.exp(a_ - s_),
            "pair_over_anchor": None if None in (a_, p_) else math.exp(p_ - a_),
            "ratio": None if None in (s_, p_) else math.exp(p_ - s_),
        }
    return {"cells": out}


def main():
    rows = load(sys.argv[1])
    v = first_pass_cells(rows)
    print("# Evidence for PREREG-pass-2 (generated by table_evidence_pass_2.py)\n")
    for f in (baseline, drift, oltp, short_cells, reuse, cost):
        print(f(rows, v))


if __name__ == "__main__":
    main()
