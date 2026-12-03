"""Verdicts per cell from the rows of a study (PREREG sections 8 to 10). Pure functions over rows; no engine, no host."""
import json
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


def engine_versions(rows):
    """{backend: sorted engine versions} over the valid runs of the given rows."""
    out = {}
    for r in rows:
        if r.get("valid") and r.get("engine_version"):
            out.setdefault(r["backend"], set()).add(r["engine_version"])
    return {b: sorted(v) for b, v in out.items()}


def verdicts(rows, classes=None):
    """Returns {"cells": {cell: {...}}, "classes": {class: verdict}, "aa": {...}}.

    PREREG-parallel-v2: the baseline of a cell is its anchor runs (the cell alone on the same cpus as its pair runs, same pass), and the bound
    comes from the spread of those anchors, computed here before any parallel row is read. The solo rows (12 cpus, reused from the first pass,
    plus new ones for q17) are a separate column and the reference of the A/A control; they carry no verdict. A table OLTP cell is decided by the
    interval of its ratio (`core.verdict_oltp`), not by the bound."""
    anchors = by_cell(valid(rows, "anchor"))
    fam = {cid: {"family": rs[0]["lane"] + "/" + rs[0]["backend"], "solo": rs} for cid, rs in anchors.items()}
    bnd = core.bounds(fam)
    solo = by_cell(valid(rows, "solo"))
    par = by_cell([r for r in valid(rows, "parallel") if r.get("role") == "data"])
    solo_means = {}
    for cid, rs in solo.items():
        ix = [core.run_index(r["metrics"]) for r in rs]
        ix = [x for x in ix if x is not None]
        if ix:
            solo_means[cid] = statistics.mean(ix)
    versions = {"solo": engine_versions(valid(rows, "solo")), "pass": engine_versions(valid(rows, "anchor") + valid(rows, "parallel"))}
    solo_ok = all(set(v) <= set(versions["pass"].get(b, v)) for b, v in versions["solo"].items())
    aa = check_drift(rows, solo_means)
    aa_clean = all(v.get("clean") for v in aa.values()) and all(v.get("n", 0) >= 3 for v in aa.values())

    def med_of(rs):
        return {m: statistics.median([r["metrics"][m] for r in rs if r["metrics"].get(m)]) for m in (rs[0]["metrics"] if rs else {}) if any(r["metrics"].get(m) for r in rs)}

    cells = {}
    for cid, a in sorted(anchors.items()):
        b = bnd.get(cid)
        p = par.get(cid, [])
        a_idx = [x for x in (core.run_index(r["metrics"]) for r in a) if x is not None]
        p_idx = [x for x in (core.run_index(r["metrics"]) for r in p) if x is not None]
        s_idx = [x for x in (core.run_index(r["metrics"]) for r in solo.get(cid, [])) if x is not None]
        caps = sum(1 for r in rows if core.cell_id(r) == cid and r.get("mode") in ("parallel",) and r.get("outcome") == "over cap" and r.get("role") == "data")
        if "/tables_oltp/" in cid:
            v, ratio, iv, why = core.verdict_oltp(p_idx, a_idx, caps)
        else:
            pm = {}
            if b:
                ss, ps = core.metric_series(a), core.metric_series(p) if p else {}
                for m, bm in b["metrics"].items():
                    if m in ps and len(ss.get(m, [])) >= 2:
                        pm[m] = (ps[m], ss[m], bm)
            v, ratio, iv, why = core.verdict(p_idx, a_idx, None if b is None else b["index"], caps, pm)
        if any(r.get("outcome") == "wrong" for r in a):
            v, why = "UNDECIDED", "the anchor answers were wrong: " + why
        cells[cid] = {"verdict": v, "ratio": ratio, "interval90": iv, "why": why, "bound": None if b is None else b["index"],
                      "n_anchor": len(a_idx), "n_parallel": len(p_idx), "n_solo": len(s_idx),
                      "anchor_over_solo": math.exp(statistics.mean(a_idx) - statistics.mean(s_idx)) if a_idx and s_idx and solo_ok else None,
                      "pair_over_anchor": ratio,
                      "solo_median": med_of(solo.get(cid, [])) if solo_ok else {}, "anchor_median": med_of(a), "parallel_median": med_of(p),
                      "aa_unclean": not aa_clean}
    cls = {}
    if classes:
        for c in core.CLASSES:
            cls[c] = core.class_verdict([cells[i]["verdict"] for i in cells if classes.get(i) == c])
    return {"cells": cells, "classes": cls, "aa": aa, "aa_clean": aa_clean, "engine_versions": versions, "solo_column_ok": solo_ok}


def table(v):
    """Markdown: solo (12 cpus), anchor (the baseline) and parallel side by side with the verdict, one line per cell."""
    lines = ["| cell | solo, 12 cpus | anchor | parallel | ratio | bound | verdict |", "|---|---|---|---|---|---|---|"]
    for cid, c in v["cells"].items():
        def fmt(d):
            return ", ".join(f"{m} {x:.4g}" for m, x in d.items()) if d else "n/a"
        ratio = "n/a" if c["ratio"] is None else f"{c['ratio']:.3f}"
        bound = "n/a" if c["bound"] is None or "/tables_oltp/" in cid else f"{c['bound']:.1%}"
        lines.append(f"| `{cid}` | {fmt(c['solo_median'])} | {fmt(c['anchor_median'])} | {fmt(c['parallel_median'])} | {ratio} | {bound} | {c['verdict']}{' (aa unclean)' if c['aa_unclean'] else ''} |")
    out = "\n".join(lines) + "\n"
    if not v.get("solo_column_ok", True):
        out += "\nThe solo column is empty: the engine versions of the reused solo rows differ from those of this pass " + json.dumps(v["engine_versions"]) + "\n"
    return out
