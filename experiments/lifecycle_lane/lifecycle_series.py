"""The per-step series and the measurements tables of the lifecycle lane (design 3.11, "What is measured"), from the rows of a study.

Per-step series are reported, not one average: for every (engine, class, step) the median over the runs with a bootstrap interval where there are two or more, the
drift of each probe against step 1 of the same run, and the ratio of step 10 to step 1. Every row of the output says `kind` (standin while the source is the stand-in).
"""

import statistics
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import table_core as core  # noqa: E402

SERIES_BOOT = 2000
SERIES_COLUMNS = [
    "backend",
    "durability_class",
    "kind",
    "vector",
    "class_flag",
    "step",
    "runs",
    "live_rows",
    "load_rate_rows_s",
    "load_rate_lo",
    "load_rate_hi",
    "size_per_live_row",
    "size_lo",
    "size_hi",
    "point_get_ms",
    "point_get_drift",
    "count_by_court_ms",
    "count_by_court_drift",
    "vector_topk_ms",
    "vector_topk_drift",
    "recall_at_10",
    "recall_drift",
]

METRICS = {  # column -> function of a step row
    "load_rate_rows_s": lambda s: s.get("load_rate_rows_s"),
    "size_per_live_row": lambda s: s.get("size_per_live_row"),
    "point_get_ms": lambda s: s["probe"].get("point_get_median_ms"),
    "count_by_court_ms": lambda s: s["probe"].get("count_by_court_median_ms"),
    "vector_topk_ms": lambda s: s["probe"].get("vector_topk_median_ms"),
    "recall_at_10": lambda s: s["probe"].get("recall_at_10"),
}


def is_data(r):
    return (
        r.get("steps")
        and r.get("valid", True)
        and r.get("role", "data") in ("data", None)
        and r.get("mode") != "static"
    )


def agg(vals):
    v = [x for x in vals if x is not None]
    if not v:
        return None, None, None
    if len(v) == 1:
        return v[0], None, None
    return core.bootstrap_median(v, resamples=SERIES_BOOT)


def series(rows):
    """One record per (engine, class, step). Drift is the probe's median over its median at step 1 of the same run; recall drift is the difference to step 1."""
    groups = {}
    for r in rows:
        if is_data(r):
            groups.setdefault((r["backend"], r["durability_class"]), []).append(r)
    out = []
    for (b, d), rs in sorted(groups.items()):
        steps = sorted({s["step"] for r in rs for s in r["steps"]})
        for st in steps:
            rec = {
                "backend": b,
                "durability_class": d,
                "kind": rs[0].get("kind"),
                "vector": rs[0].get("vector"),
                "class_flag": rs[0].get("class_flag"),
                "step": st,
                "runs": len(rs),
            }
            per = [next((s for s in r["steps"] if s["step"] == st), None) for r in rs]
            first = [next((s for s in r["steps"] if s["step"] == 1), None) for r in rs]
            rec["live_rows"] = agg([p["live_rows"] for p in per if p])[0]
            for col, fn in METRICS.items():
                vals = [fn(p) if p else None for p in per]
                m, lo, hi = agg(vals)
                rec[col] = m
                if col == "load_rate_rows_s":
                    rec["load_rate_lo"], rec["load_rate_hi"] = lo, hi
                if col == "size_per_live_row":
                    rec["size_lo"], rec["size_hi"] = lo, hi
                if col in ("point_get_ms", "count_by_court_ms", "vector_topk_ms", "recall_at_10"):
                    ratio = []
                    for v, f in zip(vals, first):
                        base = fn(f) if f else None
                        if v is not None and base:
                            ratio.append(v - base if col == "recall_at_10" else v / base)
                    key = {
                        "point_get_ms": "point_get_drift",
                        "count_by_court_ms": "count_by_court_drift",
                        "vector_topk_ms": "vector_topk_drift",
                        "recall_at_10": "recall_drift",
                    }[col]
                    rec[key] = agg(ratio)[0]
            out.append(rec)
    return out


def step_ratio(rows, backend, klass, col, last=10):
    """The ratio of step `last` to step 1 of a column, per run, with the interval over runs (None, None, None where it cannot be formed)."""
    ratios = []
    for r in rows:
        if is_data(r) and r["backend"] == backend and r["durability_class"] == klass:
            a = next((s for s in r["steps"] if s["step"] == 1), None)
            z = next((s for s in r["steps"] if s["step"] == last), None)
            if a and z and METRICS[col](a) and METRICS[col](z) is not None:
                ratios.append(METRICS[col](z) / METRICS[col](a))
    return agg(ratios)


def fmt(x, nd=2):
    if x is None:
        return "-"
    return f"{x:,.{nd}f}" if isinstance(x, float) else f"{x:,}"


def measurements_md(rows, ser=None):
    """The tables of the lane: the step series, maintenance, clean restart (cold and warm), memory after restart and the kills. Generated from the rows, never typed."""
    ser = ser if ser is not None else series(rows)
    lines = [
        "Source: kind `standin` (a seeded synthetic set of the shape of the Caselaw single-vector set; never a result of the study).",
        "",
    ]
    lines += [
        "### Per-step series",
        "",
        "| engine | class | flag | vector | step | runs | live rows | load rows/s | size B per live row | point get ms | drift | count by court ms | drift | recall@10 | recall drift |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in ser:
        lines.append(
            f"| {r['backend']} | {r['durability_class']} | {r['class_flag'] or ''} | {r['vector']} | {r['step']} | {r['runs']} | {fmt(r['live_rows'], 0)} | {fmt(r['load_rate_rows_s'], 0)} | "
            f"{fmt(r['size_per_live_row'], 1)} | {fmt(r['point_get_ms'], 4)} | {fmt(r['point_get_drift'])} | {fmt(r['count_by_court_ms'], 4)} | {fmt(r['count_by_court_drift'])} | "
            f"{fmt(r['recall_at_10'], 3)} | {fmt(r['recall_drift'], 3)} |"
        )
    data_rows = [r for r in rows if is_data(r)]
    lines += [
        "",
        "### Space after maintenance",
        "",
        "| engine | class | step | form | size before B | size after B | time s |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in data_rows:
        for s in r["steps"]:
            m = s.get("maintain")
            if m:
                lines.append(
                    f"| {r['backend']} | {r['durability_class']} | {s['step']} | {m['form']} | {fmt(m['size_before'], 0)} | {fmt(m['size_after'], 0)} | {fmt(m['time_s'], 4)} |"
                )
    lines += [
        "",
        "### Clean restart and memory after restart",
        "",
        "| engine | class | step | stop s | warm first answer s | cold first answer s | cold verified | resident share | answers equal | RssAnon before MiB | after first MiB | idle MiB | RssFile after first MiB | memory is of |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    def mib(x):
        return None if x is None else x / 2**20

    for r in data_rows:
        for s in r["steps"]:
            rs = s.get("restart")
            if rs:
                w, c = rs["warm"], rs["cold"]
                lines.append(
                    f"| {r['backend']} | {r['durability_class']} | {s['step']} | {fmt(rs['stop_s'], 4)} | {fmt(w['first_answer_s'], 4)} | {fmt(c['first_answer_s'], 4)} | "
                    f"{c.get('verified_cold')} | {fmt(c.get('resident_fraction'), 3)} | {w['answer_equal'] and c['answer_equal']} | {fmt(mib(rs['mem_before'].get('RssAnon')), 1)} | "
                    f"{fmt(mib(c['mem_after_first'].get('RssAnon')), 1)} | {fmt(mib(c['mem_idle'].get('RssAnon')), 1)} | {fmt(mib(c['mem_after_first'].get('RssFile')), 1)} | {rs.get('mem_of', 'the engine process')} |"
                )
    lines += [
        "",
        "### Ratio of step 10 to step 1",
        "",
        "| engine | class | load rate | size per live row | point get | count by court | runs |",
        "|---|---|---|---|---|---|---|",
    ]
    seen = set()
    for r in data_rows:
        k = (r["backend"], r["durability_class"])
        if k in seen:
            continue
        seen.add(k)
        cells = []
        for col in ("load_rate_rows_s", "size_per_live_row", "point_get_ms", "count_by_court_ms"):
            m, lo, hi = step_ratio(rows, *k, col)
            cells.append("-" if m is None else (f"{m:.2f}" + (f" [{lo:.2f}, {hi:.2f}]" if lo is not None else "")))
        lines.append(
            f"| {k[0]} | {k[1]} | "
            + " | ".join(cells)
            + f" | {sum(1 for x in data_rows if (x['backend'], x['durability_class']) == k)} |"
        )
    lines += [
        "",
        "### Kill and continue (a process kill cannot show the fsync difference; results say what was lost, never `durable`)",
        "",
        "| engine | class | kills | planned | lost acknowledged writes | lost suffix (ops, max) | oldest lost age (ms) | window flag | failures | unacknowledged present | recovery s (median) | what the kills showed |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        if r.get("kills") is not None and r.get("workload") == "kill":
            ks = r["kills"]
            lost = sum((k["invariants"].get("INV2", {}).get("lost_writes") or 0) for k in ks)
            suffix = max([(k["invariants"].get("INV2", {}).get("lost_suffix_ops") or 0) for k in ks] or [0])
            unack = sum((k["invariants"].get("INV8", {}).get("unacked_present") or 0) for k in ks)
            rec = [k["recovery_s"] for k in ks if k.get("recovery_s")]
            lines.append(
                f"| {r['backend']} | {r['durability_class']} | {len(ks)} | {r.get('kills_planned')} | {lost} | {suffix} | {fmt(r.get('lost_age_ms_max'), 0)} | {r.get('window_flag') or ''} | {', '.join(r.get('failures') or []) or 'none'} | {unack} | "
                f"{fmt(statistics.median(rec) if rec else None, 4)} | {r.get('summary')} |"
            )
    return "\n".join(lines) + "\n"
