#!/usr/bin/env python3
# REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT RUN. Applies the pre-registered rules of README section 3 to the result files. Stdlib only. Every number printed here is computed from rows.jsonl and runs/*.tsv, never typed.
#   uv run --no-project python -I score.py --out <out dir> --data <data dir> [--stage a|b|c|d|dry] [--smoke]
# Statuses: PASS, FAIL (a zero-tolerance rule broke), FINDING (an expectation or sanity bound broke: reported as a result about the engine, not as a failure of the study), INCOMPLETE (data missing or too few repetitions: never PASS), INFO.
# Exit code 1 when any FAIL or INCOMPLETE line was printed.
import argparse
import glob
import json
import math
import os
import re
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--data", required=True)
ap.add_argument("--stage", default="all")
ap.add_argument("--smoke", action="store_true")
A = ap.parse_args()
SMALL = A.smoke or A.stage == "dry"
MIN_REPS = 20 if SMALL else 200
MIN_SEEDS = 1 if SMALL else 5
BAD = [0]


def say(rule, status, msg):
    if status in ("FAIL", "INCOMPLETE"):
        BAD[0] += 1
    print(f"RULE {rule} {status} {msg}")


def load_rows():
    rows = []
    for p in sorted(glob.glob(os.path.join(A.out, "**", "rows.jsonl"), recursive=True)):
        with open(p, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    r["_dir"] = os.path.relpath(os.path.dirname(p), A.out)
                    rows.append(r)
    return rows


ROWS = load_rows()


def part(name):
    return [r for r in ROWS if r.get("part") == name]


# ------------------------------------------------------------------ metrics (the same definitions as Common.java, README section 3)
def read_run(path):
    run = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                q, d, _rank, s = line.rstrip("\n").split("\t")
                run.setdefault(q, []).append((d, float(s)))
    return run


def read_qrels(ds):
    q = {}
    with open(os.path.join(A.data, ds, "qrels", "test.tsv"), encoding="utf-8") as f:
        next(f)
        for line in f:
            if line.strip():
                a = line.rstrip("\n").split("\t")
                q.setdefault(a[0], {})[a[1]] = int(a[2])
    return q


def read_queries(ds):  # query ids of queries.jsonl in file order (the order Common.queries() reads them in)
    ids = []
    with open(os.path.join(A.data, ds, "queries.jsonl"), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                ids.append(str(json.loads(line)["_id"]))
    return ids


def trec_order(items):  # score descending, ties by document id descending
    return [d for d, _ in sorted(items, key=lambda x: (x[1], x[0]), reverse=True)]


def ndcg(order, rel, k):
    dcg = sum(rel.get(d, 0) / math.log2(i + 2) for i, d in enumerate(order[:k]) if rel.get(d, 0) > 0)
    ideal = sorted((g for g in rel.values() if g > 0), reverse=True)
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal[:k]))
    return dcg / idcg if idcg else 0.0


def recall(order, rel, k):
    tot = sum(1 for g in rel.values() if g > 0)
    return sum(1 for d in order[:k] if rel.get(d, 0) > 0) / tot if tot else 0.0


def evaluate(run, qr, qids=None):
    # 2026-11-11 (R1 FAILed on nfcorpus): the mean is over the queries of the run's query set that have a positive label, as Common.evaluate does.
    # A run file has NO line for a query whose answer was empty, so looping over the run's own keys skipped those queries (nDCG too high by
    # n_queries / n_evaluated, 308 of 323 for en); an empty answer scores 0. qids = the query set the engine was asked; None = the run's keys.
    n = r = c = 0
    for q in (run.keys() if qids is None else qids):
        rel = qr.get(q)
        if not rel or not any(g > 0 for g in rel.values()):
            continue
        o = trec_order(run.get(q, []))
        n += ndcg(o, rel, 10)
        r += recall(o, rel, 100)
        c += 1
    return (n / c, r / c, c) if c else (0.0, 0.0, 0)


# ------------------------------------------------------------------ groups a, e
def rules_a():
    table = {}
    nq = {(r["dataset"], r["tag"]): r["n_queries"] for r in part("a-rel")}  # the queries the Java run was asked (first n_queries with a test label)
    for p in sorted(glob.glob(os.path.join(A.out, "**", "runs", "*.tsv"), recursive=True)):
        m = re.match(r"^(arcade|lucene|fts5|tantivy)-(std|stop|en)-(.+)-(full|dry)\.tsv$", os.path.basename(p))
        if not m:
            continue
        e, an, ds, tag = m.groups()
        try:
            qr = read_qrels(ds)
            ids = [q for q in read_queries(ds) if q in qr]
            k = nq.get((ds, tag))
            if k is not None:
                if len(ids) < k:
                    say("R1", "FAIL", f"query set of {ds} {tag}: the Java run was asked {k} queries, only {len(ids)} have a test label here")
                ids = ids[:k]
            table[(ds, tag, an, e)] = evaluate(read_run(p), qr, ids)
        except OSError as ex:
            say("R1", "INCOMPLETE", f"cannot score {p}: {ex}")
    if not table:
        say("R1", "INCOMPLETE", "no run files")
        return
    bad = 0
    for r in part("a-rel"):  # R1: the Java metric code and this independent Python code agree on every Java-written run
        k = (r["dataset"], r["tag"], r["analyzer"], r["engine"])
        if k in table and (abs(table[k][0] - r["ndcg10"]) > 1e-9 or abs(table[k][1] - r["recall100"]) > 1e-9):
            bad += 1
            say("R1", "FAIL", f"Java and Python metrics differ for {k}: java ndcg {r['ndcg10']!r} python {table[k][0]!r}")
    if not bad:
        say("R1", "PASS", f"Java and Python metrics agree (1e-9) on {len(part('a-rel'))} Java-written runs; {len(table)} runs scored")
    print("\nRelevance (descriptive, README R3): dataset tag analyzer engine -> nDCG@10 recall@100 (queries evaluated)")
    for k in sorted(table):
        print("  %-9s %-4s %-4s %-8s ndcg10=%.4f recall100=%.4f (n=%d)" % (k + table[k]))
    for (ds, tag, an, e), v in sorted(table.items()):  # R2
        if e == "arcade" and (ds, tag, an, "lucene") in table:
            d = abs(v[0] - table[(ds, tag, an, "lucene")][0])
            say("R2", "PASS" if d <= 0.02 else "FINDING", f"{ds} {tag} {an}: |ArcadeDB - Lucene| nDCG@10 = {d:.4f} (bound 0.02)" + ("" if d <= 0.02 else ": a finding about the engine's scoring"))
        elif e == "arcade":
            say("R2", "INCOMPLETE", f"{ds} {an}: no Lucene run to compare")
    for r in part("a-variant"):
        n = r["queries_where_S1_and_S2_differ"]
        say("R3", "PASS" if n == 0 else "FINDING", f"{r['dataset']} {r['analyzer']}: SQL with and without ORDER BY $score return the same top-100 order on all but {n} of {r['n_queries']} queries")
    print("\nLatency (descriptive, R4): engine analyzer dataset n_docs variant -> p50 / p99 / mean ms (samples; p99 marked * under 1000 samples)")
    for r in sorted(part("a-lat"), key=lambda r: (r["dataset"], r["engine"], r["analyzer"], r["n_docs"], r["variant"])):
        star = "*" if r["samples"] < 1000 else ""
        print("  %-8s %-4s %-9s n=%-7d S%d p50=%.3f p99=%.3f%s mean=%.3f ms (%d samples)" % (r["engine"], r["analyzer"], r["dataset"], r["n_docs"], r["variant"], r["p50_ms"], r["p99_ms"], star, r["mean_ms"], r["samples"]))
    say("R4", "INFO" if part("a-lat") else "INCOMPLETE", f"{len(part('a-lat'))} latency cells (no verdict)")


def rules_e():
    mem = part("e-mem")
    if not mem:
        say("R8", "INCOMPLETE", "no memory rows")
        return
    print("\nMemory, disk, load rate (descriptive, R8)")
    by = {(r["dataset"], r["engine"], r["variant"]): r for r in mem}
    for k in sorted(by):
        r = by[k]
        print("  %-9s %-8s %-8s docs=%d load=%.0f ms (%.0f docs/s) heap_after_load=%s MB rss=%s MB disk=%.2f MB" % (k + (r["n_docs"], r["load_ms"], r["docs_per_s_load"], "%.0f" % r["heap_after_load_mb"] if "heap_after_load_mb" in r else "n/a",
              "%.0f" % r["vmrss_mb"] if "vmrss_mb" in r else "ru_maxrss %.0f" % r["ru_maxrss_mb"], r["disk_bytes"] / 1048576)))
    for ds in sorted({k[0] for k in by}):
        if (ds, "arcade", "noindex") in by and (ds, "arcade", "after") in by:
            print("  %s ArcadeDB index bytes (after - noindex) = %.2f MB" % (ds, (by[(ds, "arcade", "after")]["disk_bytes"] - by[(ds, "arcade", "noindex")]["disk_bytes"]) / 1048576))
    say("R8", "INFO", f"{len(mem)} memory rows (no verdict)")


# ------------------------------------------------------------------ groups c, d
def rules_cd():
    fr = part("c-fresh")
    modes = {"same-thread", "other-thread", "uncommitted-in-tx", "update", "delete"}
    dirs = sorted({r["_dir"] for r in fr})
    if not fr:
        say("R5", "INCOMPLETE", "no freshness rows")
    for d in dirs:
        got = {r["mode"]: r for r in fr if r["_dir"] == d}
        if set(got) != modes:
            say("R5", "INCOMPLETE", f"{d}: modes {sorted(got)} instead of {sorted(modes)}")
            continue
        for m in sorted(modes):
            r = got[m]
            if r["reps"] < MIN_REPS:
                say("R5", "INCOMPLETE", f"{d} {m}: {r['reps']} reps, need {MIN_REPS}")
            elif r["first_call_misses"] or r["other_violations"]:
                say("R5", "FAIL", f"{d} {m}: first-call misses {r['first_call_misses']}, isolation or stale violations {r['other_violations']} in {r['reps']} reps")
            else:
                say("R5", "PASS", f"{d} {m}: 0 misses, 0 violations in {r['reps']} reps; commit to first hit p50 {r['commit_to_first_hit_us_p50']:.0f} us, p99 {r['p99']:.0f} us, max {r['max']:.0f} us")
    ch = part("d-churn")
    byd = {}
    for r in ch:
        byd.setdefault(r["_dir"].rsplit("-s", 1)[0], []).append(r)
    if not ch:
        say("R6", "INCOMPLETE", "no churn rows")
    for d, rs in sorted(byd.items()):
        seeds = {r["seed"] for r in rs}
        tot = {t: sum(r["mismatches"] for r in rs if r["type"] == t) for t in ("D1", "D2", "D3")}
        if len(seeds) < MIN_SEEDS:
            say("R6", "INCOMPLETE", f"{d}: {len(seeds)} seeds, need {MIN_SEEDS}")
        else:
            say("R6", "PASS" if not any(tot.values()) else "FAIL", f"{d}: mismatches over {len(seeds)} seeds: STRING index D1 {tot['D1']}, two-property D2 {tot['D2']}, LIST BY ITEM D3 {tot['D3']}")
        print(f"  LIST BY ITEM update-loss fix carried at this release ({d}): {'YES (0 mismatches)' if tot['D3'] == 0 and len(seeds) >= MIN_SEEDS else 'NO or not shown (see the line above)'}")
    for r in part("d-drift"):
        ok = r["keys_in_only_one"] == 0 and r["max_rel_score_diff"] <= 1e-4
        say("R7", "PASS" if ok else "FAIL", f"{r['_dir']} seed {r['seed']}: {r['keys']} (query,doc) scores, {r['keys_in_only_one']} in only one index, max relative difference {r['max_rel_score_diff']:.3g} (bound 1e-4)")
    if not part("d-drift"):
        say("R7", "INCOMPLETE", "no drift rows")


def rules_f():
    h = part("f-hybrid")
    if not h:
        say("R9", "INCOMPLETE", "no hybrid rows")
        return
    for r in h:
        if r["errors"] or r["short_results"] or r["duplicate_ids"]:
            say("R9", "FAIL", f"{r['_dir']} {r['system']}: errors {r['errors']}, results under 10 rows {r['short_results']}, duplicate ids {r['duplicate_ids']} in {r['queries']} queries")
    if not any(r["errors"] or r["short_results"] or r["duplicate_ids"] for r in h):
        say("R9", "PASS", f"{len(h)} (seed, system) rows: no SQL error, 10 rows every time, no duplicate ids")
    agg = {}
    for r in h:
        a = agg.setdefault(r["system"], [0, 0, 0])
        a[0] += r["p10_F1_topic"]
        a[1] += r["p10_F2_topic_recent"]
        a[2] += 1
    print("\nHybrid P@10 (mean over seeds; F1 = topic, F2 = topic and newest 20 percent)")
    for s, a in agg.items():
        print("  %-10s F1=%.3f F2=%.3f (seeds %d)" % (s, a[0] / a[2], a[1] / a[2], a[2]))
    if all(k in agg for k in ("text", "vector", "RRF")):
        f1 = {k: agg[k][0] / agg[k][2] for k in agg}
        ok = f1["RRF"] >= max(f1["text"], f1["vector"]) - 0.02
        say("R10", "PASS" if ok else "FINDING", f"RRF F1 {f1['RRF']:.3f} vs best single leg {max(f1['text'], f1['vector']):.3f} (expectation: not below it by more than 0.02, the two corruptions are independent by construction)")
    else:
        say("R10", "INCOMPLETE", "text, vector or RRF row missing")


# ------------------------------------------------------------------ group g
def close(a, b):
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


def groups(items):
    g = []
    for d, s in items:
        if g and close(g[-1][0], s):
            g[-1][1].add(d)
        else:
            g.append([s, {d}])
    return g


def compare(x, y):
    if not x or not y:
        return "EMPTY"
    if [d for d, _ in x] == [d for d, _ in y]:
        return "SAME"
    gx, gy = groups(x), groups(y)
    if [sorted(g[1]) for g in gx] == [sorted(g[1]) for g in gy]:
        return "TIE-PERMUTATION"
    if [sorted(g[1]) for g in gx[:-1]] == [sorted(g[1]) for g in gy[:-1]] and close(gx[-1][0], gy[-1][0]):
        return "TIE-AT-CUTOFF"
    return "DIFF"


def rules_g():
    found = False
    for p in sorted(glob.glob(os.path.join(A.out, "**", "runs", "sql-*.tsv"), recursive=True)):
        found = True
        d = os.path.dirname(p)
        ds = os.path.basename(p)[len("sql-"):-4]
        runs = {}
        for s in ("sql", "cypher", "pg-sql", "pg-cypher"):
            q = os.path.join(d, f"{s}-{ds}.tsv")
            runs[s] = read_run(q) if os.path.exists(q) else None
        for other, required in (("cypher", True), ("pg-sql", True), ("pg-cypher", False)):
            if runs[other] is None:
                say("R11", "INCOMPLETE" if required else "INFO", f"{ds}: no {other} run file")
                continue
            res = {"SAME": [], "TIE-PERMUTATION": [], "TIE-AT-CUTOFF": [], "DIFF": [], "EMPTY": []}
            sc = []
            for q in runs["sql"]:
                a, b = runs["sql"][q], runs[other].get(q, [])
                st = compare(a, b)
                res[st].append(q)
                bm = dict(b)
                for did, s1 in a:
                    if did in bm and not close(s1, bm[did]):
                        sc.append((q, did, s1, bm[did]))
            n = len(runs["sql"])
            hard = res["DIFF"] + res["EMPTY"]
            status = "PASS" if not hard and not sc else ("FAIL" if required else "INFO")
            say("R11", status, f"{ds} sql vs {other}: {n} queries; same {len(res['SAME'])}, tie-permutation {len(res['TIE-PERMUTATION'])}, tie-at-cutoff {len(res['TIE-AT-CUTOFF'])}, different {len(res['DIFF'])}, empty {len(res['EMPTY'])}; score differences over 1e-6: {len(sc)}")
            for q in hard:
                print(f"    FINDING {ds} {other} query {q}: sql {[d for d, _ in runs['sql'][q]][:10]} other {[d for d, _ in runs[other].get(q, [])][:10]}")
            for t in sc[:20]:
                print(f"    FINDING {ds} {other} query {t[0]} doc {t[1]}: score sql {t[2]!r} other {t[3]!r}")
            for q in res["TIE-PERMUTATION"] + res["TIE-AT-CUTOFF"]:
                print(f"    listed ({'tie permutation' if q in res['TIE-PERMUTATION'] else 'tie at cutoff'}) {ds} {other} query {q}")
    if not found:
        say("R11", "INCOMPLETE", "no dialect run files")
    for r in part("g-probe") + part("g-pg-probe") + part("g-embedded") + part("g-pg"):
        print("  " + json.dumps({k: v for k, v in r.items() if k != "_dir"}))


def rules_validity():
    metas = part("a-meta")
    arc = [r for r in metas if r["engine"] == "arcade"]
    if A.stage in ("a", "dry", "all") and not arc:
        say("R12", "INCOMPLETE", "no ArcadeDB a-meta row (engine version not recorded)")
    for r in arc:
        if "a3a5d12457" not in str(r.get("engine_version", "")):
            say("R12", "FAIL", f"engine_version {r.get('engine_version')!r} does not name a3a5d12457")
    for p in glob.glob(os.path.join(A.out, "**", "*.out"), recursive=True):
        with open(p, encoding="utf-8", errors="replace") as f:
            if "CHECK FAIL" in f.read():
                say("R12", "FAIL", f"CHECK FAIL in {p}")
    if arc and not BAD[0]:
        say("R12", "PASS", "engine version names a3a5d12457 in every ArcadeDB run; no CHECK FAIL in the logs")


st = A.stage
if st in ("a", "dry", "all"):
    rules_a()
if st in ("b", "dry", "all"):
    rules_cd()
    rules_e()
if st in ("c", "dry", "all"):
    rules_f()
if st in ("d", "dry", "all"):
    rules_g()
rules_validity()
print(f"\nscore.py: {BAD[0]} FAIL or INCOMPLETE line(s)")
sys.exit(1 if BAD[0] else 0)
