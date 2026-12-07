#!/usr/bin/env python3
"""rows.jsonl -> tables for RESULTS.md (pin vs new, per cell, per metric).

ratio = new median / pin median, for every metric (lower-is-better metrics
improve below 1, throughputs improve above 1). spread = (max - min) / median
over an arm's 3 reps, the larger of the two arms. A change counts only when
it exceeds BOTH 10% and that spread; "worse" rows are the regressions.
"""
import json
import os
import re
import statistics as st
import sys

NOTES = os.path.dirname(os.path.abspath(__file__))
ROWS = os.path.join(NOTES, "rows.jsonl")
TRIAGE = os.path.join(NOTES, "triage_full.txt")


def _rate(nkeys, tkey):
    def f(o):
        try:
            return sum(float(o[k]) for k in nkeys) / float(o[tkey])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return None
    return f


def _first(*keys):
    def f(o):
        for k in keys:
            if o.get(k) is not None:
                return o[k]
        return None
    return f


def _overlay(which, field):
    """sparse multipass: pass 0 is cold; warm = median over the 5 warm passes."""
    def f(passes):
        if not isinstance(passes, list) or not passes:
            return None
        if which == "cold":
            return passes[0].get(field)
        vals = [p.get(field) for p in passes[1:] if p.get(field) is not None]
        return st.median(vals) if vals else None
    return f


def _overlay0(field):
    def f(passes):
        return passes[0].get(field) if isinstance(passes, list) and passes else None
    return f


def _sparse_rate(passes):
    try:
        return passes[0]["n_docs"] / passes[0]["build_s"]
    except (KeyError, TypeError, IndexError, ZeroDivisionError):
        return None


# (label, getter, higher_is_better, triage (table, column) or None, sub_ms_risk)
DOCS_OLTP = [
    ("ingest documents/s", _rate(("n_lineitem", "n_part"), "build_s"), True, "ingest documents/s"),
    ("ingest total s", "build_s", False, "ingest total s"),
    ("ingest s (load only)", "ingest_s", False, "ingest s"),
    ("index s", "index_s", False, "index s"),
    ("new-order p50 ms", "neworder_p50_ms", False, "new-order p50 ms"),
    ("new-order p99 ms", "neworder_p99_ms", False, "new-order p99 ms"),
    ("payment p50 ms", "payment_p50_ms", False, "payment p50 ms"),
    ("insert p50 ms", "crud_insert_p50_ms", False, "insert p50 ms"),
    ("read p50 ms", "crud_read_p50_ms", False, "read p50 ms"),
    ("update p50 ms", "crud_update_p50_ms", False, "update p50 ms"),
    ("delete p50 ms", "crud_delete_p50_ms", False, "delete p50 ms"),
    ("OLTP ops/s", "oltp_ops_per_s", True, "OLTP ops/s"),
    ("cold first query ms", "cold_first_query_ms", False, None),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
DOCS_OLAP = [
    ("Q1 p50 ms", "q1_ms", False, "Q1 p50 ms"), ("Q1 p99 ms (max of 5)", "q1_p99_ms", False, "Q1 p99 ms"),
    ("Q6 p50 ms", "q6_ms", False, "Q6 p50 ms"), ("top parts p50 ms", "top_parts_ms", False, "top parts p50 ms"),
    ("ship mode p50 ms", "ship_mode_ms", False, "ship mode p50 ms"), ("by month p50 ms", "by_month_ms", False, "by month p50 ms"),
    ("cold first query ms", "cold_first_query_ms", False, "cold first query ms"),
    ("ingest documents/s", _rate(("n_lineitem", "n_part"), "build_s"), True, "ingest documents/s"),
    ("ingest total s", "build_s", False, "ingest total s"),
    ("ingest s (load only)", "ingest_s", False, "ingest s"),
    ("index s", "index_s", False, "index s"),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
GRAPH_OLTP = [
    ("point p50 ms", "point_p50_ms", False, "point p50 ms"),
    ("point p99 ms", "point_p99_ms", False, "point p99 ms"),
    ("1-hop p50 ms", "hop1_p50_ms", False, "1-hop p50 ms"),
    ("1-hop p99 ms", "hop1_p99_ms", False, "1-hop p99 ms"),
    ("2-hop p50 ms", "hop2_p50_ms", False, "2-hop p50 ms"),
    ("2-hop p99 ms", "hop2_p99_ms", False, "2-hop p99 ms"),
    ("3-hop filtered p50 ms", "hop3f_p50_ms", False, "3-hop filtered p50 ms"),
    ("3-hop filtered p99 ms", "hop3f_p99_ms", False, None),
    ("warm point p50 ms", "warm_point_p50_ms", False, None),
    ("warm point p99 ms", "warm_point_p99_ms", False, None),
    ("warm 1-hop p50 ms", "warm_hop1_p50_ms", False, None),
    ("warm 2-hop p50 ms", "warm_hop2_p50_ms", False, None),
    ("warm 3-hop filtered p50 ms", "warm_hop3f_p50_ms", False, None),
    ("OLTP phase total s", "oltp_total_s", False, None),
    ("insert p50 ms", "write_p50_ms", False, "insert p50 ms"),
    ("insert p99 ms", "write_p99_ms", False, None),
    ("update p50 ms", "update_p50_ms", False, "update p50 ms"),
    ("delete p50 ms", "delete_p50_ms", False, "delete p50 ms"),
    ("ingest vertices+edges/s", _rate(("n_persons_ingested", "n_edges_ingested"), "build_s"), True, "ingest vertices+edges/s"),
    ("ingest total s", "build_s", False, "ingest total s"),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
GRAPH_OLAP = [
    ("average friend age p50 ms", "friend_age_by_city_p50_ms", False, "average friend age p50 ms"),
    ("average friend age p99 ms", "friend_age_by_city_p99_ms", False, "average friend age p99 ms"),
    ("friends in same city p50 ms", "same_city_edges_p50_ms", False, "friends in same city p50 ms"),
    ("friends in same city p99 ms", "same_city_edges_p99_ms", False, "friends in same city p99 ms"),
    ("most friends p50 ms", "top_degree_p50_ms", False, "most friends p50 ms"),
    ("most friends p99 ms", "top_degree_p99_ms", False, "most friends p99 ms"),
    ("degree distribution p50 ms", "degree_dist_p50_ms", False, None),
    ("triangle count p50 ms", "triangles_p50_ms", False, None),
    ("cold first query ms", "cold_first_query_ms", False, None),
    ("ingest vertices+edges/s", _rate(("n_persons_ingested", "n_edges_ingested"), "build_s"), True, "ingest vertices+edges/s"),
    ("ingest total s", "build_s", False, "ingest total s"),
    ("view build s", "gav_build_s", False, None),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
TS = [
    ("newest reading p50 ms", _first("q_last_unbounded_ms", "q_last_ms"), False, "newest reading p50 ms"),
    ("newest reading p99 ms", "q_last_p99_ms", False, "newest reading p99 ms"),
    ("12h aggregate p50 ms", "q_global_ms", False, "12h aggregate p50 ms"),
    ("12h aggregate p99 ms", "q_global_p99_ms", False, "12h aggregate p99 ms"),
    ("per-host hourly p50 ms", "q_groupby_ms", False, None),
    ("high-usage p50 ms", "q_high_ms", False, None),
    ("grouped, ordered, limited p50 ms", "q_orderlimit_ms", False, None),
    ("cold first query ms", "cold_first_query_ms", False, None),
    ("ingest points/s", "ingest_pts_per_s", True, None),
    ("ingest total s", "ingest_s", False, None),
    ("ingest s (load only)", "load_s", False, None),
    ("index s", "index_s", False, None),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
DENSE = [
    ("ingest+index vectors/s", "build_docs_per_s", True, "ingest+index vectors/s"),
    ("ingest+index total s", "build_s", False, "ingest+index total s"),
    ("ingest s", "ingest_s", False, None),
    ("index s", "index_s", False, None),
    ("lane search p50 ms (one pass, cold)", "query_p50_ms", False, "cold p50 ms"),
    ("lane search p99 ms (one pass, cold)", "query_p99_ms", False, "cold p99 ms"),
    ("recall@10", "recall_at_10", True, None),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
SPARSE = [
    ("cold p50 ms", _overlay("cold", "query_p50_ms"), False, "cold p50 ms"),
    ("cold p99 ms", _overlay("cold", "query_p99_ms"), False, "cold p99 ms"),
    ("warm p50 ms", _overlay("warm", "query_p50_ms"), False, "warm p50 ms"),
    ("warm p99 ms", _overlay("warm", "query_p99_ms"), False, "warm p99 ms"),
    ("recall@10 (warm)", _overlay("warm", "recall_at_10"), True, None),
    ("ingest+index vectors/s", _sparse_rate, True, "ingest+index vectors/s"),
    ("ingest+index total s", _overlay0("build_s"), False, "ingest+index total s"),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
E2 = [
    ("transaction p50 ms", "hybrid_p50_ms", False, "transaction p50 ms"),
    ("transaction p99 ms", "hybrid_p99_ms", False, "transaction p99 ms"),
    ("retrieval p50 ms", "retrieval_p50_ms", False, "retrieval p50 ms"),
    ("graph-filtered search p50 ms", "filtered_p50_ms", False, "graph-filtered search p50 ms"),
    ("retrieval recall@10", "recall_retrieval", True, None),
    ("filtered recall@10", "recall_filtered", True, None),
    ("ingest+index vertices+edges/s", _rate(("n_products", "n_edges"), "build_s"), True, "ingest+index vertices+edges/s"),
    ("ingest+index total s", "build_s", False, "ingest+index total s"),
    ("ingest s", "ingest_s", False, None),
    ("index s", "index_s", False, None),
    ("peak anon MiB (sampled)", "_peak_anon", False, "peak memory GiB"),
]
SPEC = {
    "docs_oltp_sf0.01": ("Documents OLTP (l1tpc oltp, TPC-H SF0.01 ingest)", DOCS_OLTP),
    "docs_oltp_sf0.1": ("Documents OLTP (l1tpc oltp, TPC-H SF0.1 ingest)", DOCS_OLTP),
    "docs_olap_tpch1": ("Documents analytics (l1tpc olap, TPC-H SF1 = published tpch1; 5 iterations per query)", DOCS_OLAP),
    "docs_olap_sf0.1": ("Documents OLAP (l1tpc olap, TPC-H SF0.1)", DOCS_OLAP),
    "graph_oltp_sf1": ("Graph interactive (l2 oltp, LDBC SF1 persons+knows)", GRAPH_OLTP),
    "graph_oltp_micro": ("Graph interactive (l2 oltp, synthetic micro)", GRAPH_OLTP),
    "graph_olap_sf1_gav": ("Graph analytics (l2 olap, LDBC SF1 persons+knows, GAV on)", GRAPH_OLAP),
    "graph_olap_sf1_nogav": ("Graph analytics (l2 olap, LDBC SF1 persons+knows, GAV off)", GRAPH_OLAP),
    "ts_native_ts100": ("Time series (l4, native TIMESERIES type, ts100)", TS),
    "ts_doc_ts100": ("Time series (l4, document path, ts100)", TS),
    "dense_fp32_tiny": ("Dense (l3d lane row, fp32, 100k SIFT)", DENSE),
    "dense_int8_tiny": ("Dense (l3d lane row, int8, 100k SIFT)", DENSE),
    "sparse_int8_tiny": ("Sparse (l3s multipass overlay, int8, BigANN 100k)", SPARSE),
    "sparse_fp32_tiny": ("Sparse (l3s multipass overlay, fp32, BigANN 100k)", SPARSE),
    "e2_hybrid_50k": ("Cross-model (e2 hybrid, 50k products)", E2),
}
# Where each cell's PUBLISHED gap comes from: the October preview payload
# (results/web_benchmarks_next.json, pin 417314c18) at the named scale, via
# triage_by_scale_full.py -> triage_oct_by_scale.json. Time series, dense and
# graph analytics have no October table yet, so they fall back to the stock
# triage of the LIVE September page (8d6af9475, scales pooled), labelled "Sept".
PUB = {
    "docs_oltp_sf0.01": ("none", None, None),
    "docs_oltp_sf0.1": ("oct", "docs_oltp", "tpch1"),
    "docs_olap_tpch1": ("oct", "docs_olap", "tpch1"),
    "docs_olap_sf0.1": ("oct", "docs_olap", "tpch1"),
    "graph_oltp_sf1": ("oct", "l2", "sf1"),
    "graph_oltp_micro": ("none", None, None),
    "graph_olap_sf1_gav": ("sept", "l2olap", None),
    "graph_olap_sf1_nogav": ("sept", "l2olap", None),
    "ts_native_ts100": ("sept", "l4", None),
    "ts_doc_ts100": ("sept", "l4", None),
    "dense_fp32_tiny": ("sept", "l3d", None),
    "dense_int8_tiny": ("sept", "l3d", None),
    "sparse_int8_tiny": ("oct", "l3s", "tiny"),
    "sparse_fp32_tiny": ("oct", "l3s", "tiny"),
    "e2_hybrid_50k": ("oct", "e2", "e2"),
}
OCT = os.path.join(NOTES, "triage_oct_by_scale.json")


def load_oct():
    if not os.path.exists(OCT):
        return {}
    return {(r["table"], r["column"], r["scale"]): r for r in json.load(open(OCT))["rows"]}


def pub_gap(cell, col, oct_, sept):
    """Published gap to the median comparator (>1 = ArcadeDB behind the median)."""
    if not col:
        return None
    src, table, scale = PUB[cell]
    if src == "none":
        return None
    r = oct_.get((table, col, scale)) if src == "oct" else sept.get((table, col))
    return r["vs_med"] if r else None


def published(cell, col, oct_, sept):
    if not col:
        return ""
    src, table, scale = PUB[cell]
    if src == "none":
        return "(skeleton-size cell; gap mapped from the larger cell)"
    if src == "oct":
        r = oct_.get((table, col, scale))
        if not r:
            return f"no Oct {table} {scale} cell"
        return (f"{r['rank']}/{r['n']}, {r['vs_med']:.1f}x med, {r['vs_best']:.1f}x best "
                f"(ours = {r['ours_arm']} {r['ours']:.4g}) [Oct {scale}]")
    t = sept.get((table, col))
    if not t:
        return f"not in Sept triage (ArcadeDB not trailing) [Sept]"
    return (f"{t['rank']}, {t['vs_med']:.1f}x med, {t['vs_best']:.1f}x best "
            f"(ours = {t['ours_arm']} {t['ours']}) [Sept, pooled]")


def load_triage():
    t = {}
    if not os.path.exists(TRIAGE):
        return t
    pat = re.compile(r"^\s*([\d.]+)x\s+([\d.]+)x\s+(\S+)\s+(.+?)\s+(\d+)/(\d+)\s+ours=(.+?) ([\d.e+-]+) best=(.+?) ([\d.e+-]+) \|")
    for line in open(TRIAGE):
        m = pat.match(line)
        if m:
            vs_med, vs_best, tid, col, rank, n, ours_arm, ours, best_arm, best = m.groups()
            t[(tid, col.strip())] = dict(vs_med=float(vs_med), vs_best=float(vs_best), rank=f"{rank}/{n}",
                                         ours_arm=ours_arm, ours=ours, best_arm=best_arm, best=best)
    return t


def get(row, getter):
    o = row.get("out")
    if getter == "_peak_anon":
        return row.get("peak_anon_mib")
    if callable(getter):
        try:
            return getter(o)
        except Exception:  # noqa: BLE001
            return None
    if isinstance(o, dict):
        v = o.get(getter)
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    return None


def fmt(v):
    if v is None:
        return "n/a"
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 100:
        return f"{v:.1f}"
    if a >= 1:
        return f"{v:.3g}" if a < 10 else f"{v:.1f}"
    return f"{v:.3f}"


SIDE = os.path.join(NOTES, "side_env.jsonl")


def _side():
    if not os.path.exists(SIDE):
        return []
    out = []
    for l in open(SIDE):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def side_clock(row, side):
    """The run's P-core clock: per 2-s sample the fastest of cpus 0-3 (the
    busy core for a single-threaded phase), median over the run's samples."""
    a, b = row.get("ts_start"), row.get("ts_end")
    if not a or not b:
        return None, 0
    xs = [max(r["freq_khz_0_3"]) for r in side if a <= r["ts"] <= b and r.get("freq_khz_0_3")]
    return (st.median(xs) / 1000 if xs else None), len(xs)


def foreign_cpu(row, side):
    """Cores-worth of CPU on cpus 0-3 that was NOT our container's during the
    run: d(busy jiffies of cpu0-3)/100 - d(our cgroup usage_usec)/1e6, over
    d(wall) between the first and last in-run samples that carry both."""
    a, b = row.get("ts_start"), row.get("ts_end")
    xs = [r for r in side if a and b and a <= r["ts"] <= b and r.get("stat_0_3") and r.get("rf_usage_usec")]
    if len(xs) < 3:
        return None
    f, l = xs[0], xs[-1]
    busy = lambda r: sum(v[0] for v in r["stat_0_3"].values()) / 100.0
    ours = lambda r: sum(r["rf_usage_usec"].values()) / 1e6
    from datetime import datetime
    dt = (datetime.fromisoformat(l["ts"]) - datetime.fromisoformat(f["ts"])).total_seconds()
    if dt <= 0:
        return None
    return max(0.0, (busy(l) - busy(f) - (ours(l) - ours(f))) / dt)


def mem_window(row, side):
    """System memory stall (PSI some/full, ms), swap-in/out pages, and the
    container's own memory stall (ms) over the run's window; None where the
    sampler did not record memory pressure (before the 16:2x swap-in)."""
    a, b = row.get("ts_start"), row.get("ts_end")
    xs = [r for r in side if a and b and a <= r["ts"] <= b and r.get("psi_mem")]
    if len(xs) < 2:
        return None
    f, l = xs[0], xs[-1]
    d = lambda k: (l["psi_mem"].get(k, 0) - f["psi_mem"].get(k, 0)) / 1000.0
    own = [r.get("rf_mem_psi") or {} for r in xs]
    own_some = 0.0
    keys = set().union(*[o.keys() for o in own]) if own else set()
    for k in keys:
        vals = [o[k]["some_total_us"] for o in own if k in o and "some_total_us" in o[k]]
        if len(vals) >= 2:
            own_some += (vals[-1] - vals[0]) / 1000.0
    return {"sys_some_ms": d("some_total_us"), "sys_full_ms": d("full_total_us"),
            "pswpin": l["vmstat"]["pswpin"] - f["vmstat"]["pswpin"],
            "pswpout": l["vmstat"]["pswpout"] - f["vmstat"]["pswpout"],
            "own_some_ms": own_some,
            "min_avail_gb": min(r["mem_available_kb"] for r in xs if r.get("mem_available_kb")) / 2**20}


def thermal_window(row, side):
    """Median x86_pkg_temp (C) over the run, and the cpu0-3 throttle events
    (core + package counts) and throttled ms in the run's window, as rates
    per second; None before the thermal sampler (17:07 KST)."""
    a, b = row.get("ts_start"), row.get("ts_end")
    xs = [r for r in side if a and b and a <= r["ts"] <= b and r.get("thermal")]
    if len(xs) < 2:
        return None
    from datetime import datetime
    f, l = xs[0], xs[-1]
    dt = (datetime.fromisoformat(l["ts"]) - datetime.fromisoformat(f["ts"])).total_seconds() or 1.0
    def tot(r, k):
        return sum(r["thermal"][f"cpu{c}"][k] for c in range(4))
    ev = (tot(l, "core_throttle_count") - tot(f, "core_throttle_count")
          + tot(l, "package_throttle_count") - tot(f, "package_throttle_count"))
    ms = (tot(l, "core_throttle_total_time_ms") - tot(f, "core_throttle_total_time_ms")
          + tot(l, "package_throttle_total_time_ms") - tot(f, "package_throttle_total_time_ms"))
    temps = [r["thermal"]["pkg_temp_mC"] / 1000 for r in xs if r["thermal"].get("pkg_temp_mC")]
    return {"temp_c": st.median(temps) if temps else None, "events": ev, "events_per_s": ev / dt,
            "throttled_ms_per_s": ms / dt}


def fmt_th(t):
    if t is None:
        return "not recorded"
    return f"{t['temp_c']:.0f} C, {t['events_per_s']:.0f}/s"


def fmt_mw(m):
    if m is None:
        return "not recorded"
    return f"{m['sys_some_ms']:.0f}, {m['pswpin']}, {m['own_some_ms']:.0f}"


def pair_flags(rows):
    """Coordinator rule (2026-10-04): flag a pin/new PAIR when the two sides'
    recorded clocks differ by more than 10%, or either side's 1-minute load
    exceeded 6 at the start or the end of its run."""
    side = _side()
    by = {}
    for r in rows:
        if r.get("rc") == 0 and not r.get("error"):
            by.setdefault((r["cell"], r["rep"]), {})[r["arm"]] = r
    print("\n### Pair conditions (load, P-core clock, power profile) and flags\n")
    print("| cell | rep | pin load1 start/end | new load1 start/end | pin clock MHz | new clock MHz | clock diff | foreign CPU on 0-3, cores (pin/new) | host mem stall some ms, swap-in pages, own-cgroup stall ms (pin / new) | pkg temp, cpu0-3 throttle events/s (pin / new) | profile | flags |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    flagged = []
    for (cell, rep), d in sorted(by.items(), key=lambda kv: (list(SPEC).index(kv[0][0]) if kv[0][0] in SPEC else 99, kv[0][1])):
        if "pin" not in d or "new" not in d:
            continue
        loads, clocks, profs, fc, mw, th = {}, {}, set(), {}, {}, {}
        for arm in ("pin", "new"):
            r = d[arm]
            l0 = float(r["loadavg_start"][0]) if r.get("loadavg_start") else None
            l1 = float(r["loadavg_end"][0]) if r.get("loadavg_end") else None
            loads[arm] = (l0, l1)
            c, n = side_clock(r, side)
            if c is None and r.get("env_end"):
                c = max(r["env_end"]["freq_khz_0_3"]) / 1000
            clocks[arm] = c
            fc[arm] = foreign_cpu(r, side)
            mw[arm] = mem_window(r, side)
            th[arm] = thermal_window(r, side)
            for k in ("env_start", "env_end"):
                if r.get(k, {}).get("power_profile"):
                    profs.add(r[k]["power_profile"])
            if not profs and side:
                ps = {x.get("profile") for x in side if r["ts_start"] <= x["ts"] <= r.get("ts_end", "")}
                profs |= {f"acpi:{p}" for p in ps if p}
        why = []
        if any(x is not None and x > 6 for arm in loads for x in loads[arm]):
            why.append("load>6")
        cd = None
        if clocks["pin"] and clocks["new"]:
            cd = abs(clocks["pin"] - clocks["new"]) / max(clocks["pin"], clocks["new"])
            if cd > 0.10:
                why.append("clock diff>10%")
        if any(m and (m["sys_some_ms"] > 0 or m["sys_full_ms"] > 0) for m in mw.values()):
            why.append("mem stall")
        if any(m and m["pswpin"] > 0 for m in mw.values()):
            why.append("swap-in")
        if th["pin"] and th["new"]:
            ep, en = th["pin"]["events_per_s"], th["new"]["events_per_s"]
            if (ep > 0) != (en > 0) or (max(ep, en) > 0 and abs(ep - en) / max(ep, en) > 0.25):
                why.append("throttle differs")
            if (th["pin"]["temp_c"] is not None and th["new"]["temp_c"] is not None
                    and abs(th["pin"]["temp_c"] - th["new"]["temp_c"]) > 5):
                why.append("temp diff>5C")
        if len({p.replace("acpi:low-power", "power-saver") for p in profs}) > 1:
            why.append("PROFILE DIFFERS")
        if why:
            flagged.append((cell, rep, why))
        f = lambda t: "/".join("n/a" if x is None else f"{x:.2f}" for x in t)
        g = lambda x: "not recorded" if x is None else f"{x:.0f}"
        print(f"| {cell} | {rep} | {f(loads['pin'])} | {f(loads['new'])} | {g(clocks['pin'])} | {g(clocks['new'])} | "
              f"{'n/a' if cd is None else f'{cd*100:.0f}%'} | "
              f"{'/'.join('not recorded' if fc[x] is None else f'{fc[x]:.2f}' for x in ('pin', 'new'))} | "
              f"{' / '.join(fmt_mw(mw[x]) for x in ('pin', 'new'))} | "
              f"{' / '.join(fmt_th(th[x]) for x in ('pin', 'new'))} | "
              f"{', '.join(sorted(profs)) or 'not recorded'} | {', '.join(why) or 'clean'} |")
    return flagged


def main():
    from refresh_ab import row_profile
    allrows = [json.loads(l) for l in open(ROWS) if l.strip()]
    for r in allrows:
        r["_profile"] = row_profile(r)
    reruns = [r for r in allrows if r.get("tag")]
    allrows = [r for r in allrows if not r.get("tag")]
    straddle = [r for r in allrows if r["_profile"] == "straddle"]
    for prof in ("balanced", "power-saver"):
        rows = [r for r in allrows if r["_profile"] == prof]
        if rows:
            print(f"\n## Under the `{prof}` power profile"
                  + (" (PRIMARY: the standing profile since 06:19Z)" if prof == "balanced" else
                     " (before 06:19Z; never compared with balanced rows)") + "\n")
            report(rows, prof)
    if reruns:
        rerun_report(reruns, allrows)
    if straddle:
        print("\n## Runs excluded because the profile switched during them (06:19:14Z)\n")
        print("| cell | arm | rep | start (UTC) | end (UTC) | wall s |")
        print("|---|---|---|---|---|---|")
        for r in straddle:
            print(f"| {r['cell']} | {r['arm']} | {r['rep']} | {r['ts_start'][11:19]} | {r.get('ts_end', '')[11:19]} | {r.get('wall_s')} |")


def rerun_report(reruns, orig_rows):
    """Flagged pairs re-run once (tag 'rerun'): each metric that has a
    published column, the original pair's new/pin ratio beside the re-run
    pair's, under the same profile. Not merged into the medians above."""
    print("\n## Re-runs of flagged pairs (one re-run each; not merged into the medians)\n")
    by = {}
    for r in reruns:
        if r.get("rc") == 0 and not r.get("error"):
            by.setdefault((r["cell"], r["rep"], r["_profile"]), {})[r["arm"]] = r
    orig = {}
    for r in orig_rows:
        if r.get("rc") == 0 and not r.get("error"):
            orig.setdefault((r["cell"], r["rep"], r["_profile"]), {})[r["arm"]] = r
    for (cell, rep, prof), d in sorted(by.items()):
        if "pin" not in d or "new" not in d:
            print(f"- {cell} r{rep} ({prof}): re-run incomplete")
            continue
        o = orig.get((cell, rep, prof), {})
        print(f"### {cell} rep {rep} ({prof})\n")
        print("| metric | original pair new/pin | re-run pair new/pin | re-run pin | re-run new |")
        print("|---|---|---|---|---|")
        for label, getter, hib, tkey in SPEC[cell][1]:
            if not tkey and label not in ("OLTP phase total s", "3-hop filtered p99 ms"):
                continue
            rp, rn = get(d["pin"], getter), get(d["new"], getter)
            op, on = (get(o["pin"], getter), get(o["new"], getter)) if "pin" in o and "new" in o else (None, None)
            ro = f"{on / op:.2f}" if op and on is not None else "n/a"
            rr = f"{rn / rp:.2f}" if rp and rn is not None else "n/a"
            print(f"| {label} | {ro} | {rr} | {fmt(rp)} | {fmt(rn)} |")
        print()
    pair_flags(reruns)


def report(rows, prof):
    clean = [r for r in rows if r.get("rc") == 0 and not r.get("error")]
    failed = [r for r in rows if not (r.get("rc") == 0 and not r.get("error"))]
    tri = load_triage()
    oct_ = load_oct()
    order = [c for c in SPEC if any(r["cell"] == c for r in rows)]
    out = []
    verdicts = []
    for cell in order:
        title, metrics = SPEC[cell]
        cr = [r for r in clean if r["cell"] == cell]
        n_pin = sum(1 for r in cr if r["arm"] == "pin")
        n_new = sum(1 for r in cr if r["arm"] == "new")
        walls = {a: [r["wall_s"] for r in cr if r["arm"] == a] for a in ("pin", "new")}
        out.append(f"### {title}\n")
        out.append(f"Cell `{cell}`: clean reps pin={n_pin}, new={n_new}; container wall s pin "
                   f"{', '.join(fmt(x) for x in walls['pin'])} / new {', '.join(fmt(x) for x in walls['new'])}.\n")
        out.append("| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |")
        out.append("|---|---|---|---|---|---|---|")
        for label, getter, hib, tkey in metrics:
            vals = {a: [get(r, getter) for r in cr if r["arm"] == a] for a in ("pin", "new")}
            vals = {a: [float(v) for v in vs if v is not None] for a, vs in vals.items()}
            if not vals["pin"] or not vals["new"]:
                continue
            mp, mn = st.median(vals["pin"]), st.median(vals["new"])
            ratio = (mn / mp) if mp else None
            few = min(len(vals['pin']), len(vals['new'])) < 2
            sp = max(((max(v) - min(v)) / st.median(v)) if st.median(v) else 0 for v in vals.values())
            sub_ms = ("ms" in label and max(mp, mn) < 1.0)
            if ratio is None:
                verdict = "n/a"
            else:
                better = ratio > 1 if hib else ratio < 1
                change = abs(ratio - 1)
                if change <= max(0.10, sp):
                    verdict = "same"
                else:
                    verdict = "better" if better else "WORSE"
                if sub_ms:
                    verdict += " (sub-ms, unreliable)"
                if few:
                    verdict += " (n<2 per arm, no spread)"
            tr = published(cell, tkey, oct_, tri)
            gap_med = pub_gap(cell, tkey, oct_, tri)
            spread_s = "n/a (n<2)" if few else f"{sp*100:.0f}%"
            out.append(f"| {label} | {fmt(mp)} | {fmt(mn)} | {ratio:.2f} | {spread_s} | {verdict} | {tr} |"
                       if ratio is not None else f"| {label} | {fmt(mp)} | {fmt(mn)} | n/a | {spread_s} | n/a | {tr} |")
            verdicts.append(dict(cell=cell, metric=label, pin=mp, new=mn, ratio=ratio, spread=sp,
                                 verdict=verdict, published=tr, gap_med=gap_med, hib=hib, sub_ms=sub_ms,
                                 pin_vals=vals["pin"], new_vals=vals["new"]))
        # ANSWER CHECK: every deterministic query's canonical digest must be
        # identical across arms (and reps); a faster wrong answer is not faster.
        dig = {}
        for r in cr:
            o = r.get("out")
            src = o[0] if isinstance(o, list) and o else o
            if isinstance(src, dict):
                for k, v in src.items():
                    if k.endswith("_digest") and v:
                        dig.setdefault(k, {}).setdefault(r["arm"], set()).add(v)
        same = [k for k, d in dig.items() if len(d.get("pin", set()) | d.get("new", set())) == 1]
        diff = {k: d for k, d in dig.items() if k not in same}
        if dig:
            out.append(f"Answer digests: {len(same)} of {len(dig)} identical across both arms and all reps"
                       + ("." if not diff else "; DIFFERENT: " + "; ".join(
                           f"`{k}` pin={sorted(d.get('pin', []))} new={sorted(d.get('new', []))}"
                           for k, d in diff.items())))
        else:
            out.append("Answer digests: none recorded by this lane.")
        out.append("")
    print("\n".join(out))
    if failed:
        print("### Cells that did not finish clean\n")
        print("| cell | arm | rep | rc | error | oom |")
        print("|---|---|---|---|---|---|")
        for r in failed:
            print(f"| {r['cell']} | {r['arm']} | {r['rep']} | {r.get('rc')} | {r.get('error')} | {r.get('oom')} |")
        print()
    with open(os.path.join(NOTES, f"verdicts_{prof}.json"), "w") as f:
        json.dump(verdicts, f, indent=1)
    summary(verdicts)
    flagged = pair_flags(rows)
    with open(os.path.join(NOTES, f"flagged_pairs_{prof}.json"), "w") as f:
        json.dump(flagged, f, indent=1)


def summary(vs):
    """The three lists. A 'published gap' is a published cell where ArcadeDB
    trails the MEDIAN comparator (gap_med > 1). projected = published gap
    scaled by the laptop ratio: a projection for triage, not a measurement."""
    def proj(v):
        r = v["ratio"]
        return v["gap_med"] * (r if not v["hib"] else 1 / r)
    gaps = [v for v in vs if v.get("gap_med") and v["gap_med"] > 1.0 and v["ratio"]]
    print("\n#### Published gaps (behind the median engine) that newest main closed or narrowed\n")
    for v in sorted((v for v in gaps if v["verdict"].startswith("better")), key=lambda v: -v["gap_med"]):
        p = proj(v)
        tag = "CLOSED (projected at or below the median)" if p <= 1.0 else "narrowed"
        print(f"- {v['cell']} / {v['metric']}: published {v['gap_med']:.1f}x behind the median; "
              f"laptop new/pin {v['ratio']:.2f} (spread {v['spread']*100:.0f}%) -> projected {p:.1f}x, {tag}"
              + (" [sub-ms on the laptop, unreliable]" if v["sub_ms"] else "")
              + (" [n<2 per arm, no spread]" if "n<2" in v["verdict"] else ""))
    print("\n#### Published gaps unchanged on newest main\n")
    for v in sorted((v for v in gaps if v["verdict"].startswith("same")), key=lambda v: -v["gap_med"]):
        print(f"- {v['cell']} / {v['metric']}: published {v['gap_med']:.1f}x behind the median; "
              f"laptop new/pin {v['ratio']:.2f} (spread {v['spread']*100:.0f}%)"
              + (" [sub-ms on the laptop, unreliable]" if v["sub_ms"] else "")
              + (" [n<2 per arm, no spread]" if "n<2" in v["verdict"] else ""))
    print("\n#### Metrics that got WORSE on newest main (any metric, > 10% and beyond the spread)\n")
    for v in sorted((v for v in vs if v["verdict"].startswith("WORSE")), key=lambda v: -abs(1 - v["ratio"])):
        print(f"- {v['cell']} / {v['metric']}: pin {v['pin']:.4g} -> new {v['new']:.4g} "
              f"(ratio {v['ratio']:.2f}, spread {v['spread']*100:.0f}%; pin reps {[round(x, 4) for x in v['pin_vals']]}, "
              f"new reps {[round(x, 4) for x in v['new_vals']]})"
              + (" [sub-ms on the laptop, unreliable]" if v["sub_ms"] else "")
              + (" [n<2 per arm, no spread]" if "n<2" in v["verdict"] else "")
              + (f" [published gap {v['gap_med']:.1f}x]" if v.get("gap_med") else ""))


if __name__ == "__main__":
    sys.exit(main())
