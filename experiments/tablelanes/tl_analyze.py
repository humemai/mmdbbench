"""Verdicts per cell from the rows of a study (PREREG sections 8 to 10). Pure functions over rows; no engine, no host."""
import math
import statistics

import tl_core as core


def valid(rows, mode):
    return [r for r in rows if r.get("mode") == mode and r.get("valid") and r.get("outcome") in ("answered", "rewrite", "wrong") and r.get("metrics")]


def by_cell(rows):
    out = {}
    for r in rows:
        out.setdefault(core.cell_id(r), []).append(r)
    return out


def solo_stats(rows):
    """Per cell figures for the schedule: peak memory, bytes per second, busy cores, heat, wall time (medians of the valid solo runs)."""
    out = []
    for cid, rs in sorted(by_cell(valid(rows, "solo")).items()):
        def med(key, default=0.0):
            v = [r.get(key) for r in rs if r.get(key) is not None]
            return statistics.median(v) if v else default
        wall = med("wall_s", 1.0)
        io = med("io_blocks") * 512 / 1048576 + med("server_io_read_mib") + med("server_io_write_mib")
        cpu = med("cpu_s") + med("server_cpu_s")
        heat = (med("temp_max_c", None) or 0) - (med("temp_start_c", None) or 0) if any(r.get("temp_max_c") is not None for r in rs) else cpu
        out.append({"id": cid, "rss": med("maxrss_mib") + med("server_mem_peak_mib"), "io_rate": io / max(wall, 1e-6),
                    "cores": cpu / max(wall, 1e-6), "heat": heat, "wall": wall})
    return out


def check_drift(rows, solo_means):
    """The pooled A/A control: ratio of each drift check to its cell's solo mean index, start and end separately."""
    out = {}
    for when in ("start", "end"):
        ratios = []
        for r in valid(rows, "drift"):
            if r.get("when") != when:
                continue
            cid = core.cell_id(r)
            ix = core.run_index(r["metrics"])
            if cid in solo_means and ix is not None:
                ratios.append(math.exp(ix - solo_means[cid]))
        out[when] = core.aa_control(ratios)
    return out


def verdicts(rows, classes=None):
    """Returns {"cells": {cell: {...}}, "classes": {class: verdict}, "aa": {...}}."""
    solo = by_cell(valid(rows, "solo"))
    par = by_cell([r for r in valid(rows, "parallel") if r.get("role") == "data"])
    anchors = by_cell(valid(rows, "anchor"))
    fam = {cid: {"family": rs[0]["lane"] + "/" + rs[0]["backend"], "solo": rs} for cid, rs in solo.items()}
    bnd = core.bounds(fam)
    solo_means = {}
    for cid, rs in solo.items():
        ix = [core.run_index(r["metrics"]) for r in rs]
        ix = [x for x in ix if x is not None]
        if ix:
            solo_means[cid] = statistics.mean(ix)
    aa = check_drift(rows, solo_means)
    aa_clean = all(v.get("clean") for v in aa.values()) and all(v.get("n", 0) >= 3 for v in aa.values())
    cells = {}
    for cid, rs in sorted(solo.items()):
        b = bnd.get(cid)
        p = par.get(cid, [])
        s_idx = [core.run_index(r["metrics"]) for r in rs]
        p_idx = [core.run_index(r["metrics"]) for r in p]
        s_idx, p_idx = [x for x in s_idx if x is not None], [x for x in p_idx if x is not None]
        caps = sum(1 for r in rows if core.cell_id(r) == cid and r.get("mode") in ("parallel",) and r.get("outcome") == "over cap" and r.get("role") == "data")
        pm = {}
        if b:
            ss, ps = core.metric_series(rs), core.metric_series(p) if p else {}
            for m, bm in b["metrics"].items():
                if m in ps and len(ss.get(m, [])) >= 2:
                    pm[m] = (ps[m], ss[m], bm)
        v, ratio, iv, why = core.verdict(p_idx, s_idx, None if b is None else b["index"], caps, pm)
        if any(r.get("outcome") == "wrong" for r in rs):
            v, why = "UNDECIDED", "the solo answers were wrong: " + why
        a = anchors.get(cid, [])
        a_idx = [x for x in (core.run_index(r["metrics"]) for r in a) if x is not None]
        cells[cid] = {"verdict": v, "ratio": ratio, "interval90": iv, "why": why, "bound": None if b is None else b["index"],
                      "n_solo": len(s_idx), "n_parallel": len(p_idx), "n_anchor": len(a_idx),
                      "anchor_over_solo": math.exp(statistics.mean(a_idx) - statistics.mean(s_idx)) if a_idx and s_idx else None,
                      "pair_over_anchor": math.exp(statistics.mean(p_idx) - statistics.mean(a_idx)) if a_idx and p_idx else None,
                      "solo_median": {m: statistics.median([r["metrics"][m] for r in rs if r["metrics"].get(m)]) for m in rs[0]["metrics"]},
                      "parallel_median": {m: statistics.median([r["metrics"][m] for r in p if r["metrics"].get(m)]) for m in (p[0]["metrics"] if p else {})},
                      "aa_unclean": not aa_clean}
    cls = {}
    if classes:
        for c in core.CLASSES:
            cls[c] = core.class_verdict([cells[i]["verdict"] for i in cells if classes.get(i) == c])
    return {"cells": cells, "classes": cls, "aa": aa, "aa_clean": aa_clean}


def table(v):
    """Markdown: solo and parallel side by side with the verdict, one line per cell."""
    lines = ["| cell | solo | parallel | ratio | bound | verdict |", "|---|---|---|---|---|---|"]
    for cid, c in v["cells"].items():
        def fmt(d):
            return ", ".join(f"{m} {x:.4g}" for m, x in d.items()) if d else "n/a"
        ratio = "n/a" if c["ratio"] is None else f"{c['ratio']:.3f}"
        bound = "n/a" if c["bound"] is None else f"{c['bound']:.1%}"
        lines.append(f"| `{cid}` | {fmt(c['solo_median'])} | {fmt(c['parallel_median'])} | {ratio} | {bound} | {c['verdict']}{' (aa unclean)' if c['aa_unclean'] else ''} |")
    return "\n".join(lines) + "\n"
