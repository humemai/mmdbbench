# REMOVE WHEN: the next gap triage (rows after the final pass-1 stages) supersedes this one, or the 2026-10-21 NEW/CHANGED list is acted on (about Oct 25).
# Copy of ../gap-triage-20261018/triage.py with an OUTDIR argument; logic unchanged.
"""Gap triage 2026-10-13: ArcadeDB 26.10.1 against the OTHER engines measured in the SAME rows file.

READ-ONLY. Input: a scratch copy of mini's runs_page_d36b4ca3a.jsonl (the new instrument; ArcadeDB 26.10.1
official and every comparator at reps 1 to 3, same protocol). The October comparator rows of the 2026-10-10
triage are NOT used: they were measured under the older protocol.

    uv run --no-project python triage.py ROWS.jsonl

Writes cells.tsv (every arm-cell), cells.json, gaps.tsv (the top gaps) next to this file.

Rules
* Rows: rc == 0, instrument 2026-10, reps 1..3, the latest row per (lane, scale, workload, backend, rep, class).
  The graph lane's BENCH_GAV=0 rows (gav False) are a separate arm named <backend>_nogav; gav True is the published arm.
* Cell = (lane, scale, workload, durability class, column). Write columns are compared strict with strict and
  relaxed with relaxed; every other column in the relaxed class only. The graph lane also matches knows_direction.
* Columns: the 2026-10-10 triage's list (export_web.OCT_TABLE_METRICS) plus the warm second-pass columns of the
  graph and TPC lanes where the rows carry them (label starts with "warm").
* Orientation: ratio > 1 means ArcadeDB is worse. Latency/time: arcadedb / comparator. Rate: comparator / arcadedb.
* A comparator needs n >= 3 reps to enter best, median and rank. postgres_tuned is dropped (off-page arm).
* Each ArcadeDB arm (embedded, server, precision variants) is its own row; its rank is among the comparators only.
* TOP GAP: ratio vs the median comparator >= 1.5 AND the rank in the bottom third (rank > N - floor(N/3), N = comparators + 1),
  with the ArcadeDB arm at n >= 3.
"""
import collections
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OFF_PAGE = {"postgres_tuned", "arcadedb_sparse_embedded_nocompact"}


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def rate(counts, secs):
    def fn(r):
        n = sum((num(r.get(f)) or 0) for f in counts)
        t = num(r.get(secs))
        return (n / t) if (n and t) else None
    return fn


DOC_RATE = rate(("n_lineitem", "n_part"), "build_s")
GRAPH_RATE = rate(("n_persons_ingested", "n_edges_ingested"), "build_s")
E2_RATE = rate(("n_products", "n_edges"), "build_s")
M = {
    ("l1tpc", "oltp"): [
        ("neworder_p50_ms", "new-order p50 ms", "lat", True), ("neworder_p99_ms", "new-order p99 ms", "lat", False),
        ("payment_p50_ms", "payment p50 ms", "lat", False),
        ("crud_insert_p50_ms", "insert p50 ms", "lat", False), ("crud_read_p50_ms", "read p50 ms", "lat", False),
        ("crud_update_p50_ms", "update p50 ms", "lat", False), ("crud_delete_p50_ms", "delete p50 ms", "lat", False),
        ("oltp_ops_per_s", "OLTP ops/s", "rate", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        (DOC_RATE, "ingest documents/s", "rate", False), ("build_s", "ingest total s", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False)],
    ("l1tpc", "olap"): [
        ("q1_ms", "Q1 p50 ms", "lat", True), ("q1_p99_ms", "Q1 p99 ms", "lat", False),
        ("q6_ms", "Q6 p50 ms", "lat", False), ("top_parts_ms", "top parts p50 ms", "lat", False),
        ("ship_mode_ms", "ship mode p50 ms", "lat", False), ("by_month_ms", "by month p50 ms", "lat", False),
        ("warm_q1_p50_ms", "warm Q1 p50 ms", "lat", False), ("warm_q6_p50_ms", "warm Q6 p50 ms", "lat", False),
        ("warm_top_parts_p50_ms", "warm top parts p50 ms", "lat", False),
        ("warm_ship_mode_p50_ms", "warm ship mode p50 ms", "lat", False),
        ("warm_by_month_p50_ms", "warm by month p50 ms", "lat", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        (DOC_RATE, "ingest documents/s", "rate", False), ("build_s", "ingest total s", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False)],
    ("l2", "oltp"): [
        ("point_p50_ms", "point p50 ms", "lat", True), ("point_p99_ms", "point p99 ms", "lat", False),
        ("hop1_p50_ms", "1-hop p50 ms", "lat", False), ("hop2_p50_ms", "2-hop p50 ms", "lat", False),
        ("hop3f_p50_ms", "3-hop filtered p50 ms", "lat", False),
        ("warm_point_p50_ms", "warm point p50 ms", "lat", False), ("warm_hop1_p50_ms", "warm 1-hop p50 ms", "lat", False),
        ("warm_hop2_p50_ms", "warm 2-hop p50 ms", "lat", False), ("warm_hop3f_p50_ms", "warm 3-hop filtered p50 ms", "lat", False),
        ("write_p50_ms", "insert p50 ms", "lat", False), ("update_p50_ms", "update p50 ms", "lat", False),
        ("delete_p50_ms", "delete p50 ms", "lat", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        (GRAPH_RATE, "ingest vertices+edges/s", "rate", False), ("build_s", "ingest total s", "lat", False)],
    ("l2", "olap"): [
        ("friend_age_by_city_p50_ms", "average friend age p50 ms", "lat", True),
        ("same_city_edges_p50_ms", "friends in same city p50 ms", "lat", False),
        ("top_degree_p50_ms", "most friends p50 ms", "lat", False),
        ("degree_dist_p50_ms", "degree distribution p50 ms", "lat", False),
        ("triangles_p50_ms", "triangle count p50 ms", "lat", False)]
        + [("lsqb_q%d_p50_ms" % i, "LSQB Q%d p50 ms" % i, "lat", False) for i in range(1, 10)]
        + [("cold_first_query_ms", "cold first query ms", "lat", False), ("build_s", "ingest total s", "lat", False)],
    ("e2", "hybrid"): [
        ("hybrid_p50_ms", "transaction p50 ms", "lat", True), ("hybrid_p99_ms", "transaction p99 ms", "lat", False),
        ("retrieval_p50_ms", "retrieval p50 ms", "lat", False), ("filtered_p50_ms", "graph-filtered search p50 ms", "lat", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        (E2_RATE, "ingest+index vertices+edges/s", "rate", False), ("build_s", "ingest+index total s", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False)],
    ("e2", "atomicity"): [
        (E2_RATE, "ingest+index vertices+edges/s", "rate", True), ("build_s", "ingest+index total s", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False)],
    ("l3d", "search"): [
        ("query_p50_ms", "cold p50 ms", "lat", True), ("query_p99_ms", "cold p99 ms", "lat", False),
        ("mutate_insert_query_p50_ms", "after insert p50 ms", "lat", False),
        ("mutate_delete_query_p50_ms", "after delete p50 ms", "lat", False),
        ("mutate_insert_per_op_ms", "insert into index ms/vector", "lat", False),
        ("mutate_delete_per_op_ms", "delete from index ms/vector", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False),
        ("build_docs_per_s", "ingest+index vectors/s", "rate", False), ("build_s", "ingest+index total s", "lat", False)],
    ("l3s", "search"): [
        ("query_p50_ms", "p50 ms", "lat", True), ("query_p99_ms", "p99 ms", "lat", False),
        ("build_docs_per_s", "ingest+index vectors/s", "rate", False), ("build_s", "ingest+index total s", "lat", False)],
    ("l4", "ingest"): [
        (("q_last_unbounded_ms", "q_last_ms"), "newest reading p50 ms", "lat", True),
        ("q_last_p99_ms", "newest reading p99 ms", "lat", False),
        ("q_global_ms", "12h aggregate p50 ms", "lat", False), ("q_groupby_ms", "per-host hourly p50 ms", "lat", False),
        ("q_high_ms", "high-usage p50 ms", "lat", False), ("q_orderlimit_ms", "grouped, ordered, limited p50 ms", "lat", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        ("ingest_pts_per_s", "ingest points/s", "rate", False), ("ingest_s", "ingest total s", "lat", False),
        ("load_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False)],
}
WRITE_FIELDS = {"neworder_p50_ms", "payment_p50_ms", "crud_insert_p50_ms", "crud_update_p50_ms", "crud_delete_p50_ms",
                "crud_read_p50_ms", "write_p50_ms", "update_p50_ms", "delete_p50_ms", "hybrid_p50_ms"}


def fval(r, f):
    if callable(f):
        return f(r)
    if isinstance(f, tuple):
        for g in f:
            v = num(r.get(g))
            if v is not None:
                return v
        return None
    return num(r.get(f))


def fid(f):
    return "rate" if callable(f) else ("|".join(f) if isinstance(f, tuple) else f)


def is_arc(b):
    return b.startswith("arcadedb")


def load(path):
    best = {}
    n_all = 0
    for l in open(path):
        r = json.loads(l)
        n_all += 1
        if r.get("rc") != 0 or str(r.get("instrument")) != "2026-10" or r["backend"] in OFF_PAGE:
            continue
        if r.get("gav") is False:      # the graph lane's ablation arm (no analytical view) is its own arm, not a rerun
            r["backend"] = r["backend"] + "_nogav"
        if not isinstance(r.get("rep"), int) or not 1 <= r["rep"] <= 3 or (r["lane"], r["workload"]) not in M:
            continue
        k = (r["lane"], r["scale"], r["workload"], r["backend"], r["rep"], r.get("durability_class") or "relaxed")
        if k not in best or r["ts_utc"] > best[k]["ts_utc"]:
            best[k] = r
    return list(best.values()), n_all


def cens_key(f):
    """The row's censor flag for a metric: <query>_censored for <query>_p50_ms / <query>_ms / warm_<query>_p50_ms."""
    if not isinstance(f, str):
        return "_none"
    b = f
    for suf in ("_p50_ms", "_p99_ms", "_ms"):
        if b.endswith(suf):
            b = b[:-len(suf)]
            break
    return b + "_censored"


def cells(rows, lane, wl, scale, cls, metric, direction):
    f = metric[0]
    d = collections.defaultdict(list)
    for r in rows:
        if (r["lane"], r["scale"], r["workload"]) != (lane, scale, wl) or (r.get("durability_class") or "relaxed") != cls:
            continue
        if lane == "l2" and (r.get("knows_direction") or "") != direction:
            continue
        v = fval(r, f)
        if v is None:
            continue
        if isinstance(f, str) and f in ("index_s", "ingest_s", "load_s", "build_s") and v <= 0:
            continue
        if f == "index_s" and v < 0.05:
            continue
        d[r["backend"]].append((v, r))
    out = {}
    for b, vs in d.items():
        v = [x[0] for x in vs]
        rs = [x[1] for x in vs]
        rec = [x for x in (num(r.get("recall_at_10")) for r in rs) if x is not None]
        out[b] = dict(val=statistics.median(v), lo=min(v), hi=max(v), n=len(v), topology=rs[0].get("topology"),
                      recall=statistics.median(rec) if rec else None,
                      cens=sum(1 for r in rs if r.get(cens_key(f)) is True))
    return out


def ratio(low, mine, ref):
    if low:
        return mine / ref if ref else float("inf")
    return ref / mine if mine else float("inf")


def bottom_third(rank, n):
    return rank > n - n // 3


def main(path, HERE):
    rows, n_all = load(path)
    keys = sorted({(r["lane"], r["workload"], r["scale"]) for r in rows})
    out = []
    for lane, wl, scale in keys:
        for metric in M[(lane, wl)]:
            f, label, kind, head = metric
            low = kind == "lat"
            for cls in ("relaxed", "strict"):
                if cls == "strict" and not (isinstance(f, str) and f in WRITE_FIELDS):
                    continue
                dirs = sorted({(r.get("knows_direction") or "") for r in rows if r["lane"] == lane}) if lane == "l2" else [""]
                for dr in dirs:
                    C = cells(rows, lane, wl, scale, cls, metric, dr)
                    comps = {b: v for b, v in C.items() if not is_arc(b) and v["n"] >= 3}
                    partial = sorted("%s(n%d)" % (b, v["n"]) for b, v in C.items() if not is_arc(b) and v["n"] < 3)
                    if not comps:
                        continue
                    cv = sorted(v["val"] for v in comps.values())
                    med = statistics.median(cv)
                    pick = (min if low else max)
                    for arm, a in C.items():
                        if not is_arc(arm):
                            continue
                        b = pick(comps, key=lambda x: comps[x]["val"])
                        peers = {x: v for x, v in comps.items() if v["topology"] == a["topology"]}
                        bp = pick(peers, key=lambda x: peers[x]["val"]) if peers else None
                        rec = None
                        if a["recall"] is not None and fid(f) in ("query_p50_ms", "query_p99_ms"):
                            rm = {x: v for x, v in comps.items() if v["recall"] is not None and v["recall"] >= a["recall"] - 0.05}
                            rec = pick(rm, key=lambda x: rm[x]["val"]) if rm else None
                        N = len(comps) + 1
                        rank = 1 + sum(1 for x in cv if (x < a["val"] if low else x > a["val"]))
                        out.append(dict(
                            lane=lane, scale=scale, workload=wl, cls=cls, dir=dr, metric=label, field=fid(f), headline=head,
                            arm=arm, topology=a["topology"], arc=a["val"], arc_lo=a["lo"], arc_hi=a["hi"], arc_n=a["n"],
                            arc_cens=a["cens"], best=b, best_val=comps[b]["val"], best_n=comps[b]["n"],
                            r_best=ratio(low, a["val"], comps[b]["val"]),
                            peer=bp, r_peer=ratio(low, a["val"], peers[bp]["val"]) if bp else None,
                            r_rm=ratio(low, a["val"], comps[rec]["val"]) if rec else None, rm=rec,
                            cmp_median=med, r_med=ratio(low, a["val"], med), rank=rank, N=N, partial=partial,
                            cmp_cens=sum(v["cens"] for v in comps.values()),
                            allcmp=[(x, v["val"], v["n"]) for x, v in sorted(comps.items(), key=lambda kv: kv[1]["val"], reverse=not low)]))
    for o in out:
        o["top"] = bool(o["r_med"] >= 1.5 and bottom_third(o["rank"], o["N"]) and o["arc_n"] >= 3)
    json.dump(out, open(os.path.join(HERE, "cells.json"), "w"), indent=1, default=str)
    cols = ["lane", "scale", "workload", "class", "dir", "metric", "headline", "arm", "topology", "arc_med", "arc_min", "arc_max",
            "arc_n", "arc_censored_reps", "best_cmp", "best_val", "best_n", "ratio_vs_best", "peer_cmp", "ratio_vs_peer",
            "recall_matched_cmp", "ratio_vs_recall_matched", "cmp_median", "ratio_vs_median", "rank", "of", "partial_cmps",
            "cmp_censored_reps", "top_gap", "comparators_best_first"]
    g = lambda x: "" if x is None else ("%.5g" % x if isinstance(x, float) else str(x))
    with open(os.path.join(HERE, "cells.tsv"), "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for o in out:
            fh.write("\t".join(g(x) for x in [
                o["lane"], o["scale"], o["workload"], o["cls"], o["dir"], o["metric"], int(o["headline"]), o["arm"], o["topology"],
                o["arc"], o["arc_lo"], o["arc_hi"], o["arc_n"], o["arc_cens"], o["best"], o["best_val"], o["best_n"], o["r_best"],
                o["peer"], o["r_peer"], o["rm"], o["r_rm"], o["cmp_median"], o["r_med"], o["rank"], o["N"], ",".join(o["partial"]),
                o["cmp_cens"], int(o["top"]),
                "; ".join("%s=%.4g(n%d)" % (b, v, n) for b, v, n in o["allcmp"])]) + "\n")
    top = sorted((o for o in out if o["top"]), key=lambda o: -o["r_med"])
    with open(os.path.join(HERE, "gaps.tsv"), "w") as fh:
        fh.write("\t".join(["lane", "scale", "workload", "class", "metric", "headline", "arm", "arc_med", "arc_n", "best_cmp", "ratio_vs_best",
                            "ratio_vs_peer", "ratio_vs_median", "rank", "of", "cmp_censored_reps", "arc_censored_reps"]) + "\n")
        for o in top:
            fh.write("\t".join(g(x) for x in [o["lane"], o["scale"], o["workload"], o["cls"], o["metric"], int(o["headline"]), o["arm"],
                                              o["arc"], o["arc_n"], o["best"], o["r_best"], o["r_peer"], o["r_med"], o["rank"], o["N"],
                                              o["cmp_cens"], o["arc_cens"]]) + "\n")
    json.dump(dict(rows_kept=len(rows), rows_in_file=n_all), open(os.path.join(HERE, "meta.json"), "w"))
    print("rows kept: %d of %d; arm-cells: %d; top gaps: %d" % (len(rows), n_all, len(out), len(top)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
