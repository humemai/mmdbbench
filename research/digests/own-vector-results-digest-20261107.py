"""Digest of the own-vector 100k results (own-vector-20261107): every number in the markdown is computed here from the result files and logs, none is typed.

Run:  uv run --no-project python -I research/own-vector-results-digest-20261107.py      (from .notes/bench; writes the .md next to this file)
Reads (read-only): the results/*.jsonl of the harness (build-scratch), the smoke run with the 20k table, the logs/ of the repro directory, the measure-queue markers, the ledger,
MEASURE-QUEUE.txt, queue-lines.txt, CORES.md, quiet_build.sh and a few harness sources (for what the code does, not for numbers).
Re-run it after more groups land; the missing-groups section and the ratio table update themselves.
"""
import glob
import datetime
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
REPRO = os.path.join(BENCH, "repros", "own-vector-20261107")
LOGS = os.path.join(REPRO, "logs")
SRC = os.path.join(REPRO, "src")
RES = os.environ.get("OWNVEC_RES") or "$BUILD_SCRATCH/own-vector-20261107/results"   # OWNVEC_RES: a snapshot of the results (queue_archive_rehearse.sh)
SMOKE20K = os.path.join(RES, "smoke-20261107-173508")
MQ = os.environ.get("OWNVEC_MQ") or "$BUILD_SCRATCH/measure-queue"   # OWNVEC_MQ: a copy of the marker names (queue_archive_rehearse.sh)
LEDGER = "$BUILD_SCRATCH/measure-ledger.log"
QOUT = "$BUILD_SCRATCH/measure-queue.out"
OUT = os.path.join(HERE, "own-vector-results-digest-20261107.md")
N = 100000
DATASETS = ["sift128", "dbpedia768", "dbpedia1536"]
TARGETS = [0.95, 0.99]
GROUPS = ["jvector", "yardstick", "graph", "flat", "tier", "ivf"]


# ---------------------------------------------------------------- loading
def load(path):
    rows = []
    with open(path) as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if line:
                r = json.loads(line)
                r["_file"] = os.path.relpath(path, "~") if path.startswith("~") else path
                r["_line"] = i
                rows.append(r)
    return rows


def dedupe(rows):
    """last row wins per key (a re-run appends); returns rows and the number of dropped duplicates"""
    seen, order, dropped = {}, [], 0
    for r in rows:
        k = (r.get("cmd"), r.get("index"), r.get("ctor"), r.get("dataset"), r.get("n"), r.get("sweep_key"), r.get("sweep_val"), r.get("set"), r.get("text"))
        if k in seen:
            dropped += 1
            order[seen[k]] = None
        seen[k] = len(order)
        order.append(r)
    return [r for r in order if r is not None], dropped


def num(x, d=1):
    return "n/a" if x is None else ("%.*f" % (d, x))


def qps(r):
    return None if not r.get("mean_us") else 1e6 / r["mean_us"]


def md(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out) + "\n"


def read_text(path):
    with open(path, errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------- selectors
def series(rows, index, ctor, dataset, n=N, set_=None):
    out = {}
    for r in rows:
        if r.get("cmd") == "recall" and r["index"] == index and r["dataset"] == dataset and r["n"] == n and (ctor is None or r["ctor"] == ctor) and (set_ is None or r["set"] == set_):
            if r.get("sweep_key") == "efSearch" and r.get("sweep_val") == "0":
                continue  # jvector default beam, listed first in the 20k smoke but not on the ef axis; kept in the tables, left out of the equal-recall series
            out[(r["ctor"], r["sweep_val"])] = r
    return list(out.values())


def at_recall(ser, target):
    """series in sweep order (efSearch rising); linear interpolation of p50/p99 in recall between the two points that bracket the target; None when not bracketed"""
    for i, r in enumerate(ser):
        if r["recall10"] >= target:
            if i == 0:
                return None
            a, b = ser[i - 1], r
            if b["recall10"] == a["recall10"]:
                return None
            t = (target - a["recall10"]) / (b["recall10"] - a["recall10"])
            return {"p50": a["p50_us"] + t * (b["p50_us"] - a["p50_us"]), "p99": a["p99_us"] + t * (b["p99_us"] - a["p99_us"]), "how": "interp %s..%s" % (a["sweep_val"], b["sweep_val"]),
                    "recall": target}
    return None


def nearest(ser, target):
    if not ser:
        return None
    r = min(ser, key=lambda x: (abs(x["recall10"] - target), -x["recall10"]))
    return {"p50": r["p50_us"], "p99": r["p99_us"], "how": "nearest %s" % r["sweep_val"], "recall": r["recall10"]}


def point(ser, target):
    """interpolated point when the series brackets the target, else the nearest config; the flag says which"""
    a = at_recall(ser, target)
    if a:
        return a, True
    return nearest(ser, target), False


def compare(num_ser, den_ser, target):
    """ratio num/den at the target recall; interpolated only when both series bracket it, else the nearest configs of both"""
    if not num_ser or not den_ser:
        return None
    a, b = at_recall(num_ser, target), at_recall(den_ser, target)
    if a and b:
        return {"method": "interpolated", "r50": a["p50"] / b["p50"], "r99": a["p99"] / b["p99"], "a": a, "b": b}
    a, b = nearest(num_ser, target), nearest(den_ser, target)
    return {"method": "nearest configs", "r50": a["p50"] / b["p50"], "r99": a["p99"] / b["p99"], "a": a, "b": b}


def cell(c):
    if c is None:
        return "no rows yet"
    return "%.2fx (%s)" % (c["r50"], "interp" if c["method"] == "interpolated" else "nearest")


# ---------------------------------------------------------------- data
rec_all, d1 = dedupe(load(os.path.join(RES, "recall.jsonl")))
mix_all, d2 = dedupe(load(os.path.join(RES, "mixed.jsonl")))
ys_all, d3 = dedupe(load(os.path.join(RES, "yardstick.jsonl")))
gt_all, d4 = dedupe(load(os.path.join(RES, "gt.jsonl")))
dups = d1 + d2 + d3 + d4
hdr_j = [r for r in rec_all if r.get("cmd") == "header"][0]
hdr_y = [r for r in ys_all if r.get("cmd") == "header"][0]
rec = [r for r in rec_all if r.get("cmd") == "recall"]
ys = [r for r in ys_all if r.get("cmd") == "recall"]
ys_notes = [r for r in ys_all if r.get("cmd") == "note"]
ys_skips = [r for r in ys_all if r.get("cmd") == "skip"]
mixed = [r for r in mix_all if r.get("cmd") == "mixed"]
s_rec = [r for r in dedupe(load(os.path.join(SMOKE20K, "recall.jsonl")))[0] if r.get("cmd") == "recall" and r["dataset"] == "sift128" and r["n"] == 20000]
s_ys = [r for r in dedupe(load(os.path.join(SMOKE20K, "yardstick.jsonl")))[0] if r.get("cmd") == "recall" and r["dataset"] == "sift128" and r["n"] == 20000]
s_mix = [r for r in dedupe(load(os.path.join(SMOKE20K, "mixed.jsonl")))[0] if r.get("cmd") == "mixed"]

KERNEL_FLAT = {"NONE": "fp32 exact, Vector API (README)", "SQ8": "Sq8Kernel.DEFAULT (source: DEFAULT = F8X4), not recorded in the row", "BINARY": "sign bits + popcount, fp32 rerank (README)"}
jv_provider = sorted(set(re.findall(r"provider=(\w+)", "".join(read_text(p) for p in glob.glob(os.path.join(LOGS, "*-jvector.out"))))))
jv_threads = sorted(set(re.findall(r"threads=(\d+)", "".join(read_text(p) for p in glob.glob(os.path.join(LOGS, "*-jvector.out"))))))
jv_params = sorted(set(re.findall(r"M=(\d+) beamWidth=(\d+) overflow=([\d.]+) alpha=([\d.]+)", "".join(read_text(p) for p in glob.glob(os.path.join(LOGS, "*-jvector.out"))))))


def kernel_of(r):
    if r["index"] == "jvector":
        return "jvector " + "/".join(jv_provider)
    if r["index"] == "graph":
        return "Kern.java, Vector API"
    if r["index"] == "flat":
        q = re.search(r"quant=(\w+)", r["ctor"]).group(1)
        return KERNEL_FLAT[q]
    return "?"


def java_table(rows, cfg):
    t = []
    for r in rows:
        t.append([cfg(r), "%.4f" % r["recall10"], num(r["p50_us"]), num(r["p99_us"]), num(qps(r), 0), num(r["build_s"], 1), num(r["bytes_held_mb"]), num(r["heap_delta_mb"]), num(r["rss_mb"]), kernel_of(r)])
    return md(["config", "recall@10", "p50 us", "p99 us", "QPS", "build s", "held MB", "heapDelta MB", "RSS MB", "kernel"], t)


def ys_table(rows, cfg):
    t = []
    for r in rows:
        t.append([cfg(r), "%.4f" % r["recall10"], num(r["p50_us"]), num(r["p99_us"]), num(qps(r), 0), num(r["build_s"], 1), num(r.get("rss_delta_mb")), str(r.get("threads"))])
    return md(["config", "recall@10", "p50 us", "p99 us", "QPS", "build s", "RSS delta MB", "threads"], t)


L = []
w = L.append
w("# Own-vector 100k results digest (2026-11-07)\n")
w("Generated by `research/own-vector-results-digest-20261107.py`; every number below is computed from the result files. Source files: `%s/{recall,mixed,yardstick,gt}.jsonl` (100k rows), `%s/*.jsonl` (the 20k smoke table), `repros/own-vector-20261107/logs/`. All rows are untimed single runs (MEASURE=0 queue lines, one run per config), so they are descriptive, not a verdict (DECISIONS #240). Duplicate rows dropped on load (re-runs append, last wins): %d.\n" % (os.path.relpath(RES, "~"), os.path.relpath(SMOKE20K, "~"), dups))
w("Environment from the file headers: cpu `%s`, isa `%s`, kernel `%s`, JDK `%s`, JVM flags `%s`; yardstick python `%s`. Latency is one query per call, 1000 queries, 3 timed passes after 1 warm pass, p50 and p99 over 3000 samples. QPS in the tables is derived as 1e6 / mean_us (single thread, sequential). Memory columns: `held` = index-reported bytes, `heapDelta` = live Java heap delta after full GC with the dataset loaded, `RSS` = JVM process RSS; yardstick `RSS delta` = process RSS delta around the build (all resident memory, can only overstate).\n" % (
    hdr_j["cpu"], hdr_j["isa"], hdr_j["kernel"], hdr_j["jdk"], hdr_j["jvm_flags"], hdr_y["python"]))

w("Snapshot: generated %s KST; newest result row in recall/mixed/yardstick: %s. A job still running at that time is marked in section 4; re-run this script after it lands.\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), max(r["ts"] for r in rec + mixed + ys if r.get("ts"))))

# ---------------------------------------------------------------- (0) the earlier 20k table
w("## 0. The earlier chat table (20k SIFT128) against the files\n")
claims = [
    ("graph ef50 p50", 54, lambda: [r for r in s_rec if r["index"] == "graph" and r["sweep_val"] == "50"], lambda: [r for r in rec if r["index"] == "graph" and r["dataset"] == "sift128" and r["ctor"] == "" and r["sweep_val"] == "50"]),
    ("hnswlib ef50 p50 (M16/efc200)", 35, lambda: [r for r in s_ys if r["index"] == "hnswlib" and r["sweep_val"] == "50"], lambda: [r for r in ys if r["index"] == "hnswlib" and r["dataset"] == "sift128" and r["ctor"].startswith("M=16") and r["sweep_val"] == "50"]),
    ("FAISS HNSW ef50 p50 (M16/efc200)", 39, lambda: [r for r in s_ys if r["index"] == "faiss-hnsw" and r["sweep_val"] == "50"], lambda: [r for r in ys if r["index"] == "faiss-hnsw" and r["dataset"] == "sift128" and r["ctor"].startswith("M=16") and r["sweep_val"] == "50"]),
    ("jvector ef50 p50", 95, lambda: [r for r in s_rec if r["index"] == "jvector" and r["ctor"] == "" and r["sweep_val"] == "50"], lambda: [r for r in rec if r["index"] == "jvector" and r["dataset"] == "sift128" and r["ctor"] == "" and r["sweep_val"] == "50"]),
    ("exact scan p50 (harness `brute`, 100k: flat quant=NONE)", 422, lambda: [r for r in s_rec if r["index"] == "brute"], lambda: [r for r in rec if r["index"] == "flat" and r["dataset"] == "sift128" and r["ctor"] == "quant=NONE"]),
    ("FAISS flat p50", 240, lambda: [r for r in s_ys if r["index"] == "faiss-flat"], lambda: [r for r in ys if r["index"] == "faiss-flat" and r["dataset"] == "sift128"]),
    ("tier ef50 p50", 131, lambda: [r for r in s_rec if r["index"] == "tier" and r["sweep_val"] == "50"], lambda: [r for r in rec if r["index"] == "tier" and r["dataset"] == "sift128" and r["sweep_val"] == "50"]),
]
t, bad, bigger = [], 0, []
for name, claim, f20, f100 in claims:
    a, b = f20(), f100()
    if not a:
        t.append([name, claim, "NO ROW", "-", "-", "-"])
        bad += 1
        continue
    r = a[-1]
    if b:
        bigger.append(b[-1]["p50_us"] > r["p50_us"])
    ok = int(round(r["p50_us"])) == claim
    bad += 0 if ok else 1
    t.append([name, claim, "%.3f (n=%d, %s:%d)" % (r["p50_us"], r["n"], r["_file"].split("/")[-2] + "/" + r["_file"].split("/")[-1], r["_line"]), "agrees" if ok else "**DISAGREES**",
              "%.4f" % r["recall10"], ("%.3f" % b[-1]["p50_us"] + " (recall %.4f)" % b[-1]["recall10"]) if b else "no 100k row yet"])
w(md(["chat table entry", "chat value us", "file value us (20k, sift128)", "check", "recall@10 at 20k", "same config at 100k, us"], t))
w("Result: %s All %d chat entries are 20k SIFT128 rows from the harness smoke run `%s` (each row's `n` field is 20000), not 100k. The 100k numbers in the last column are %s the chat values (%d of %d entries with a 100k row); do not quote the chat table as 100k.\n" % (
    "**%d of %d entries disagree with the files.**" % (bad, len(claims)) if bad else "all %d entries agree with the files (rounded to the integer)." % len(claims), len(claims), os.path.relpath(SMOKE20K, "~"),
    "larger than" if all(bigger) else "not all larger than", sum(bigger), len(bigger)))

w("### 20k SIFT128 table (smoke run, same harness, untimed)\n")
t = []
for r in s_rec:
    if r["dataset"] == "sift128":
        t.append(["harness", r["index"], r["ctor"] or "-", "%s=%s" % (r["sweep_key"], r["sweep_val"]) if r["sweep_key"] else "-", "%.4f" % r["recall10"], num(r["p50_us"]), num(r["p99_us"]), num(qps(r), 0), num(r["build_s"], 1), num(r["bytes_held_mb"])])
for r in s_ys:
    t.append(["yardstick", r["index"], r["ctor"], "%s=%s" % (r["sweep_key"], r["sweep_val"]) if r["sweep_key"] else "-", "%.4f" % r["recall10"], num(r["p50_us"]), num(r["p99_us"]), num(qps(r), 0), num(r["build_s"], 1), num(r.get("rss_delta_mb")) + " (RSS delta)"])
w(md(["arm", "index", "ctor", "sweep", "recall@10", "p50 us", "p99 us", "QPS", "build s", "memory MB"], t))
t = []
for tg in TARGETS:
    sj = lambda ix, c=None: series(s_rec, ix, c, "sift128", n=20000)
    sy = lambda ix, c: series(s_ys, ix, c, "sift128", n=20000)
    for lab, a, b in [("graph / hnswlib M16", sj("graph", ""), sy("hnswlib", "M=16,efConstruction=200")), ("graph / FAISS-HNSW M16", sj("graph", ""), sy("faiss-hnsw", "M=16,efConstruction=200")),
                      ("jvector / hnswlib M16 (no M32 run at 20k)", sj("jvector", ""), sy("hnswlib", "M=16,efConstruction=200")), ("jvector / graph", sj("jvector", ""), sj("graph", ""))]:
        c = compare(a, b, tg)
        t.append([lab, tg, cell(c), "%.2f" % c["r99"] if c else "-", "%s %.1f us (recall %.4f)" % (c["a"]["how"], c["a"]["p50"], c["a"]["recall"]) if c else "-", "%s %.1f us (recall %.4f)" % (c["b"]["how"], c["b"]["p50"], c["b"]["recall"]) if c else "-"])
w("Equal-recall ratios at 20k (numerator / denominator p50; >1 means the numerator is slower):\n")
w(md(["pair", "target recall", "p50 ratio", "p99 ratio", "numerator point", "denominator point"], t))

# ---------------------------------------------------------------- (1) tables per dataset and group
w("## 1. Results per dataset and group (n=100000, nq=1000)\n")
for ds in DATASETS:
    w("### %s\n" % ds)
    gtr = [r for r in gt_all if r.get("cmd") == "gt" and r["dataset"] == ds and r["n"] == N]
    if gtr:
        w("Ground truth: %s, k=%d, %.2f s; check: `%s`.\n" % (gtr[-1]["metric"], gtr[-1]["k"], gtr[-1]["seconds"], gtr[-1]["check"]))
    # jvector
    jv = series(rec, "jvector", "", ds)
    w("#### jvector 4.0.2 (fp32 graph, M/beamWidth/overflow/alpha from the log: %s)\n" % "; ".join("M=%s beamWidth=%s overflow=%s alpha=%s" % p for p in jv_params))
    if jv:
        w(java_table(jv, lambda r: "efSearch=%s" % r["sweep_val"]))
    else:
        w("no rows\n")
    bq = series(rec, "jvector", "arm=bq", ds)
    if bq:
        w("jvector BQ arm (efSearch=100, rerankFactor swept):\n")
        w(java_table(bq, lambda r: "arm=bq, %s, rerankFactor=%s" % (r["set"], r["sweep_val"])))
    else:
        w("jvector BQ arm: no 100k rows (suite.sh skips it on sift128, see section 3).\n")
    # yardstick
    w("#### yardstick (C++ or Rust library via Python, single query per call; not an ArcadeDB path)\n")
    for ix, ctor in sorted(set((r["index"], r["ctor"]) for r in ys if r["dataset"] == ds), key=lambda k: [r["_line"] for r in ys if r["dataset"] == ds and (r["index"], r["ctor"]) == k][0]):
        rows = series(ys, ix, ctor, ds)
        w("%s, `%s`:\n" % (ix, ctor))
        w(ys_table(rows, lambda r: ("%s=%s" % (r["sweep_key"], r["sweep_val"])) if r["sweep_key"] else "exact"))
    sk = [x for x in ys_skips if x["dataset"] == ds]
    if sk:
        w("yardstick rows that did not run (skip rows): %s.\n" % "; ".join("%s: `%s`" % (x["index"], x["text"]) for x in sk))
    # graph
    w("#### graph tier (GraphIndex, defaults M=16 efConstruction=200)\n")
    g1, g2 = series(rec, "graph", "", ds), series(rec, "graph", "sq8=true", ds)
    if g1 or g2:
        w(java_table(g1 + g2, lambda r: "%s efSearch=%s" % ("sq8" if r["ctor"] else "fp32", r["sweep_val"])))
    else:
        w("no rows yet (see section 4).\n")
    # flat
    w("#### flat tier (FlatIndex)\n")
    fl = [r for r in rec if r["index"] == "flat" and r["dataset"] == ds and r["n"] == N]
    if fl:
        def fcfg(r):
            q = re.search(r"quant=(\w+)", r["ctor"]).group(1)
            m = re.search(r"rerankFactor=(\d+)", r["ctor"])
            return "%s%s" % (q, " rerankFactor=%s" % m.group(1) if m else "")
        w(java_table(fl, fcfg))
    else:
        w("no rows yet.\n")
    w("#### tier (TieredIndex) and ivf (IvfIndex)\n")
    ti, iv = [r for r in rec if r["index"] == "tier" and r["dataset"] == ds], [r for r in rec if r["index"] == "ivf" and r["dataset"] == ds]
    w("tier: %s. ivf: %s.\n" % ("%d rows" % len(ti) if ti else "no rows yet", "%d rows" % len(iv) if iv else "no rows yet"))
    # mixed
    w("#### mixed workload (1 insert then 4 queries per turn, 500 turns)\n")
    mr = [r for r in mixed if r["dataset"] == ds and r["n"] == N]
    if mr:
        w(md(["index", "ctor / set", "query p50 us", "query p99 us", "insert p50 us", "insert p99 us", "fresh-hit rate", "build s", "held MB"],
             [[r["index"], (r["ctor"] + " " + r["set"]).strip() or "-", num(r["q_p50_us"]), num(r["q_p99_us"]), num(r["ins_p50_us"], 3), num(r["ins_p99_us"], 1), "%.3f" % r["fresh_hit_rate"], num(r["build_s"], 1), num(r["bytes_held_mb"])] for r in mr]))
    else:
        w("no rows.\n")

# ---------------------------------------------------------------- (2) Java vs C++
w("## 2. Java vs C++ at equal recall (p50, single thread)\n")
w("Method: for each pair and target recall (%s), if both series have a point at or above and a point below the target, p50 (and p99) are linearly interpolated in recall between the two bracketing sweep points (so the figure is a straight-line estimate on a convex curve, biased the same way for both sides); otherwise the nearest configs (closest recall) of both sides are compared directly and the cell says `nearest`, with the recalls in the detail table. Ratio = Java p50 / C++ p50 unless the pair says otherwise; above 1 means the first-named side is slower. Build-parameter pairing: graph tier defaults (M=16, efConstruction=200) against hnswlib and FAISS HNSW built with M=16, efConstruction=200; jvector (M=32, beamWidth=100 in its log) against the M=32, efConstruction=100 builds, the parameters the yardstick docstring names as ArcadeDB's.\n" % ", ".join(str(x) for x in TARGETS))

pairs = [
    ("graph tier / hnswlib (M16, efc200)", lambda ds: series(rec, "graph", "", ds), lambda ds: series(ys, "hnswlib", "M=16,efConstruction=200", ds)),
    ("graph tier / FAISS HNSW (M16, efc200)", lambda ds: series(rec, "graph", "", ds), lambda ds: series(ys, "faiss-hnsw", "M=16,efConstruction=200", ds)),
    ("jvector / hnswlib (M32, efc100)", lambda ds: series(rec, "jvector", "", ds), lambda ds: series(ys, "hnswlib", "M=32,efConstruction=100", ds)),
    ("jvector / FAISS HNSW (M32, efc100)", lambda ds: series(rec, "jvector", "", ds), lambda ds: series(ys, "faiss-hnsw", "M=32,efConstruction=100", ds)),
    ("jvector / graph tier (jvector slower if above 1)", lambda ds: series(rec, "jvector", "", ds), lambda ds: series(rec, "graph", "", ds)),
]
summary, detail = [], []
for lab, fa, fb in pairs:
    for tg in TARGETS:
        row = [lab, tg]
        for ds in DATASETS:
            c = compare(fa(ds), fb(ds), tg)
            row.append(cell(c))
            if c:
                detail.append([lab, ds, tg, c["method"], "%.1f / %.1f" % (c["a"]["p50"], c["a"]["p99"]), "%s (recall %.4f)" % (c["a"]["how"], c["a"]["recall"]), "%.1f / %.1f" % (c["b"]["p50"], c["b"]["p99"]),
                               "%s (recall %.4f)" % (c["b"]["how"], c["b"]["recall"]), "%.2f / %.2f" % (c["r50"], c["r99"])])
        summary.append(row)
# flat vs FAISS flat
for lab, pick in [("our exact flat scan (quant=NONE) / FAISS flat (exact), recall 1.0 both", lambda ds: [r for r in rec if r["index"] == "flat" and r["dataset"] == ds and r["ctor"] == "quant=NONE"]),
                  ("our best quantized flat with recall >= 0.99 / FAISS flat", None)]:
    row = [lab, "-"]
    for ds in DATASETS:
        ff = [r for r in ys if r["index"] == "faiss-flat" and r["dataset"] == ds]
        if pick:
            fa = pick(ds)
        else:
            fa = sorted([r for r in rec if r["index"] == "flat" and r["dataset"] == ds and r["recall10"] >= 0.99 and "quant=NONE" not in r["ctor"]], key=lambda r: r["p50_us"])[:1]
        if fa and ff:
            row.append("%.2fx (%s p50 %.1f vs %.1f us, recall %.4f vs %.4f)" % (fa[0]["p50_us"] / ff[-1]["p50_us"], fa[0]["ctor"].replace("quant=", ""), fa[0]["p50_us"], ff[-1]["p50_us"], fa[0]["recall10"], ff[-1]["recall10"]))
        else:
            row.append("no rows yet")
    summary.append(row)
# flat vs jvector and graph at 0.95
for tg in (0.95,):
    for lab, fb in [("our best flat with recall >= %.2f / jvector at that recall (descriptive, F1)" % tg, lambda ds: series(rec, "jvector", "", ds)), ("our best flat with recall >= %.2f / graph tier" % tg, lambda ds: series(rec, "graph", "", ds))]:
        row = [lab, tg]
        for ds in DATASETS:
            fa = sorted([r for r in rec if r["index"] == "flat" and r["dataset"] == ds and r["recall10"] >= tg], key=lambda r: r["p50_us"])[:1]
            p = point(fb(ds), tg)[0] if fb(ds) else None
            row.append("%.2fx (%s p50 %.1f vs %.1f us)" % (fa[0]["p50_us"] / p["p50"], fa[0]["ctor"].replace("quant=", ""), fa[0]["p50_us"], p["p50"]) if fa and p else "no rows yet")
        summary.append(row)
w("### Summary (ratio of p50; both sides single-threaded)\n")
w(md(["pair", "target recall"] + DATASETS, summary))
w("### Detail behind the interpolated and nearest cells\n")
w(md(["pair", "dataset", "target", "method", "numerator p50 / p99 us", "numerator point", "denominator p50 / p99 us", "denominator point", "ratio p50 / p99"], detail))
w("Same-config reading (efSearch=50 on each side, recall differs, p50 us): graph tier, hnswlib M16, FAISS HNSW M16, jvector.\n")
t = []
for ds in DATASETS:
    def at50(ser):
        x = [r for r in ser if r["sweep_val"] == "50"]
        return "%.1f (recall %.4f)" % (x[0]["p50_us"], x[0]["recall10"]) if x else "no row"
    t.append([ds, at50(series(rec, "graph", "", ds)), at50(series(ys, "hnswlib", "M=16,efConstruction=200", ds)), at50(series(ys, "faiss-hnsw", "M=16,efConstruction=200", ds)), at50(series(rec, "jvector", "", ds))])
w(md(["dataset", "graph ef50", "hnswlib M16 ef50", "FAISS HNSW M16 ef50", "jvector ef50"], t))
w("LanceDB (not in the ratio table because its latency includes the Python and Arrow query path, section 3): fastest config at recall >= 0.95 per dataset.\n")
t = []
for ds in DATASETS:
    for ix in ("lancedb-ivfpq", "lancedb-ivfhnswsq"):
        c = sorted([r for r in ys if r["index"] == ix and r["dataset"] == ds and r["recall10"] >= 0.95], key=lambda r: r["p50_us"])[:1]
        best = max([r for r in ys if r["index"] == ix and r["dataset"] == ds], key=lambda r: r["recall10"])
        t.append([ds, ix, ("nprobes/refine %s: recall %.4f, p50 %.0f us, p99 %.0f us" % (c[0]["sweep_val"], c[0]["recall10"], c[0]["p50_us"], c[0]["p99_us"])) if c else "no config reaches 0.95 (best recall %.4f at %s, p50 %.0f us)" % (best["recall10"], best["sweep_val"], best["p50_us"])])
w(md(["dataset", "index", "result"], t))

# ---------------------------------------------------------------- (3) unfair or unchecked
w("## 3. Unfair or unchecked comparisons (read from logs, rows and sources)\n")
w("### jvector BQ recall\n")
t = []
for ds in DATASETS:
    b = series(rec, "jvector", "arm=bq", ds)
    t.append([ds, "100k", ", ".join("rf=%s: %.4f" % (r["sweep_val"], r["recall10"]) for r in b) if b else "not run (suite.sh excludes BQ on sift128)"])
bq20 = [r for r in s_rec if r["index"] == "jvector" and r["ctor"] == "arm=bq" and r["dataset"] == "sift128"]
t.append(["sift128", "20k smoke", ", ".join("rf=%s: %.4f" % (r["sweep_val"], r["recall10"]) for r in bq20)])
w(md(["dataset", "n", "BQ recall@10 by rerankFactor"], t))
bq_sets = [(ds, series(rec, "jvector", "arm=bq", ds)) for ds in DATASETS] + [("sift128 20k", bq20)]
sk_txt = re.search(r"not sift128: BQ fails on non-negative data", read_text(os.path.join(SRC, "harness", "suite.sh")))
w("Reading, per series (rerankK = max(k * rerankFactor, beam) with k=10 and beam=100 in these rows, from `JvectorIndex.java`: `rerankK = Math.max(k * (arm.equals(\"fp32\") ? 1 : rf), bm)`):\n")
for nm, b in bq_sets:
    if b:
        w("- %s: rerankK by rerankFactor = %s; recall = %s. Distinct recall values: %d." % (nm, ", ".join("rf=%s: %d" % (r["sweep_val"], max(10 * int(r["sweep_val"]), 100)) for r in b), ", ".join("%.4f" % r["recall10"] for r in b), len(set(r["recall10"] for r in b))))
w("\nSo a rerankFactor whose k*rf stays under the beam does nothing (identical recall), and the 20k sift128 figure was measured at rerankK equal to the beam only: it shows BQ ranking with no real rerank, and BQ on sift128 with a larger rerankFactor was never run (suite.sh %s for skipping it at 100k). On dbpedia the BQ arm reaches recall %.4f at its largest rerankFactor. A jvector BQ latency is not used as a comparison point; the equal-recall tables use the fp32 arm only.\n" % ("states the reason" if sk_txt else "no longer states the reason", max(r["recall10"] for ds_, b in bq_sets if ds_ != "sift128 20k" for r in b)))

w("### Thread counts\n")
yth = sorted(set(str(r.get("threads")) for r in ys))
w("- jvector build runs with `threads=%s` (from its INFO line) and its `buildS` is the parallel graph build; our graph and flat tiers add vectors in one sequential loop (`Bench.buildPhase`, `for (int i = 0; i < b.n; i++) b.idx.add(...)`: %s in the source) and hnswlib is `set_num_threads(1)`, FAISS `omp_set_num_threads(1)`. Build seconds are therefore not like for like (jvector gets %s threads, the rest one). Search is one thread on every side.\n" % (
    ",".join(jv_threads), "present" if "for (int i = 0; i < b.n; i++) b.idx.add(i, b.ds.base[i]);" in read_text(os.path.join(SRC, "harness", "Bench.java")) else "NOT FOUND, re-read", ",".join(jv_threads)))
w("- yardstick `threads` field values in the rows: `%s`. LanceDB rows say `env-limited ... not verified`: LANCE_CPU_THREADS=1 and RAYON_NUM_THREADS=1 are set before the import, whether every internal Rust and tokio thread honours them was never checked, so a LanceDB latency may include more than one core. Whether OpenBLAS or the FAISS build honour OMP_NUM_THREADS=1 beyond the explicit calls was not checked either.\n" % "; ".join(yth))
w("- `cpus` field: Java rows report availableProcessors = %s; the yardstick header reports os.cpu_count() = %s, which is the machine, not the pinned set, so it says nothing about pinning.\n" % (sorted(set(r["cpus"] for r in rec)), hdr_y["cpus"]))

w("### Pinning\n")
led = read_text(QOUT).splitlines()
ownled = [l for l in led if "ownvec-" in l and " start " in l]
cpus = sorted(set(re.findall(r"cpus=([\d,\-]+)", " ".join(ownled))))
qbl = [l for l in read_text(LEDGER).splitlines() if "own-vector-20261107" in l and " start " in l]
qcpus = sorted(set(re.findall(r"cpus=([\d,\-]+)", " ".join(qbl))))
qb = [l for l in read_text(os.path.join(BENCH, "tools", "quiet_build.sh")).splitlines() if "taskset -c" in l]
w("- The runner log `measure-queue.out` records %d `ownvec-*` starts, all with cpus=%s (`MEASURE=0`, an untimed plain heavy job, not alone on the laptop); the job ledger `measure-ledger.log` records %d starts of own-vector-20261107 commands with cpus=%s. The wrapper line in `tools/quiet_build.sh` is `%s`, so the whole job, including the `uv run` yardstick process and its children, inherits that mask; this is the wrapper's declared behavior, not a per-process check: no `taskset -cp` record exists in any log, so \"yardstick ran on the same cores\" is read from the wrapper and the ledger, not observed.\n" % (len(ownled), ",".join(cpus), len(qbl), ",".join(qcpus) or "none", qb[0].strip().split("#")[0].strip() if qb else "NOT FOUND"))
cores = [l for l in read_text(os.path.join(BENCH, "CORES.md")).splitlines() if "Stateloop's browser audits are pinned" in l]
w("- Cores 8-11 are not exclusive: CORES.md says (quoted): `%s` Whether such an audit ran during any ownvec job was not recorded; no noise log (`ab.py --noise`) exists for these runs.\n" % (cores[0][cores[0].index("Cores 4-7"):][:520] if cores and "Cores 4-7" in cores[0] else (cores[0][:520] if cores else "line not found")))

w("### JIT warm-up and warm passes\n")
wu = sorted(set((r.get("warmup"), r.get("passes"), r.get("nq")) for r in rec))
mixed_warm = re.search(r"i < Math\.min\((\d+), 2 \* nq\)", read_text(os.path.join(SRC, "harness", "Bench.java")))
w("- Java recall rows: (warmup passes, timed passes, queries per pass) = %s, one fresh JVM per ctor (flat rerankFactor values rebuild inside the same JVM). One warm pass of %s queries is the only warm-up before the first sweep value of each JVM (the lowest ef, the coldest JIT state); later sweep values reuse the warmed JVM and run longer queries. Mixed rows warm with only %s queries. No steady-state check (for example repeating the first value at the end) was made.\n" % (wu, sorted(set(r["nq"] for r in rec)), mixed_warm.group(1) if mixed_warm else "?"))
flag = []
for ds in DATASETS:
    for lab, ser in [("jvector", series(rec, "jvector", "", ds)), ("graph", series(rec, "graph", "", ds)), ("graph sq8", series(rec, "graph", "sq8=true", ds))] + [(ix + " " + c, series(ys, ix, c, ds)) for ix, c in sorted(set((r["index"], r["ctor"]) for r in ys if r["dataset"] == ds))]:
        for a, b in zip(ser, ser[1:]):
            if b["p50_us"] < a["p50_us"] and ser[0]["sweep_key"] in ("efSearch", "ef", "nprobe"):
                flag.append("%s %s: p50 %.1f at %s then %.1f at %s" % (ds, lab, a["p50_us"], a["sweep_val"], b["p50_us"], b["sweep_val"]))
w("- Sweeps whose p50 falls as efSearch or nprobe rises (a sign of a cold first row): %s.\n" % ("; ".join(flag) if flag else "none"))
ylo = min(r["p50_us"] for r in ys if r["dataset"] == "sift128" and r["index"] in ("hnswlib", "faiss-hnsw") and r["recall10"] >= 0.95)
yhi = max(r["p50_us"] for r in ys if r["dataset"] == "sift128" and r["index"] in ("hnswlib", "faiss-hnsw") and r["recall10"] >= 0.95)
w("- yardstick: one untimed warm pass over the 1000 queries per sweep value, then 3 timed passes; the docstring puts the Python call overhead at a few microseconds per query (not measured here). That overhead is inside every C++ figure; it inflates the C++ side and pushes the Java/C++ ratios down (flatters Java), most at the low end: hnswlib and FAISS HNSW on sift128 at recall >= 0.95 span %.0f to %.0f us p50.\n" % (ylo, yhi))

w("### LanceDB pitfalls (from the yardstick logs)\n")
t = []
for ds in DATASETS:
    txt = read_text(os.path.join(LOGS, "%s-yardstick.out" % ds))
    tr = sorted(set(re.findall(r"training (\d+) of the (\d+) requested IVF partitions; column 'vector' holds (\d+) vectors", txt)))
    dep = len(re.findall(r"lance::dataset::scanner\] Deprecation warning", txt))
    t.append([ds, "; ".join("trained %s of %s requested partitions (%s vectors)" % x for x in tr) or "no such warning", dep, "%.1f" % (os.path.getsize(os.path.join(LOGS, "%s-yardstick.out" % ds)) / 1e6)])
w(md(["dataset", "LanceDB index-build warning", "scanner deprecation warnings (one per query)", "yardstick log MB"], t))
dep_text = re.search(r"Deprecation warning[^\n]*", read_text(os.path.join(LOGS, "sift128-yardstick.out"))).group(0)[:260]
w("- The index was asked for num_partitions=%s but LanceDB trained fewer (table above), so the LanceDB IVF configs are not the IVF the label says. The per-query deprecation warning reads: `%s`; it comes from `select([\"id\"])` dropping `_distance`, and shows that the query path does extra projection work per call.\n" % (sorted(set(re.findall(r"num_partitions=(\d+)", " ".join(r["ctor"] for r in ys if "lancedb" in r["index"])))), dep_text))
ld = [r for r in ys if "lancedb" in r["index"]]
w("- LanceDB latency includes the query builder and Arrow conversion per call (docstring: tens to hundreds of microseconds); its p50 across all rows spans %.0f to %.0f us against hnswlib and FAISS at the tens of microseconds, so the latency gap is mostly the call path and says little about the index. Its RSS delta is not comparable (data on disk).\n" % (min(r["p50_us"] for r in ld), max(r["p50_us"] for r in ld)))
w("- The recall sweep is nprobes x refine_factor (none, 10) and only IVF_PQ has the refine rows; IVF_HNSW_SQ has no efSearch-like control here, so no equal-recall pair with it is meaningful.\n")

w("### Other unchecked points\n")
w("- FAISS IVF (flat, PQ, SQ8) has no rows at all: all %d attempts (3 libs x %d datasets) are `skip` rows with `AttributeError ... '_keep_quant'` (the harness sets an attribute on a SWIG object). This is a yardstick.py bug, not a measurement; the suite listed IVF flat, IVF PQ and IVF SQ8 and none ran. Skip reasons: %s.\n" % (len(ys_skips), len(DATASETS), sorted(set(x["text"].split(":")[0] for x in ys_skips))))
w("- hnswlib reports `lib_version` = `%s` (no `__version__` attribute); FAISS %s, LanceDB %s.\n" % (sorted(set(str(r.get("lib_version")) for r in ys if r["index"] == "hnswlib")), sorted(set(str(r.get("lib_version")) for r in ys if r["index"].startswith("faiss"))), sorted(set(str(r.get("lib_version")) for r in ys if "lancedb" in r["index"]))))
w("- efSearch is not the same knob across libraries (jvector: beam = max(k,100) below 10000 vectors unless efSearch overrides, rerankK = max(k, beam) for fp32; graph tier, hnswlib and FAISS: ef). That is why the comparison is at equal recall, not at equal ef; the same-config table in section 2 is for reference only.\n")
w("- Cosine data: hnswlib and FAISS use inner product on the unit-norm dbpedia vectors (yardstick comment), the Java side uses COSINE; the ranking is the same only if the stored vectors are exactly unit norm, which was not re-verified in this digest.\n")
w("- Memory is not like for like: Java `heapDelta` counts live heap only (no off-heap, no JVM), yardstick `RSS delta` counts the whole process; neither is the index size alone.\n")
# ---------------------------------------------------------------- fairness-fix rows (harness tag own-vector-20261107-fix1): only what prints the new columns; shown only when tagged rows exist
FIX_TAG = "own-vector-20261107-fix1"
fix_ys = [r for r in ys if r.get("harness") == FIX_TAG]
fix_hdr = [r for r in ys_all if r.get("cmd") == "run_header"]
fix_rec = [r for r in rec if r.get("harness") == FIX_TAG]
if fix_ys or fix_hdr or fix_rec:
    w("### Fairness-fix rows (harness tag `%s`; n=1 per config until the DECISIONS #240 bar is met; the old rows stay in the files and are superseded)\n" % FIX_TAG)
    if fix_hdr:
        w(md(["dataset", "libs", "python", "numpy", "hnswlib", "faiss", "lancedb", "pyarrow", "os.cpu_count", "affinity", "affinity n", "thread env", "FAISS omp threads", "cosine handling"],
             [[h.get("dataset"), h.get("libs"), h.get("python"), h.get("numpy"), h.get("hnswlib"), h.get("faiss"), h.get("lancedb"), h.get("pyarrow"), h.get("cpus"), h.get("affinity"), h.get("affinity_n"),
               h.get("thread_env"), h.get("faiss_omp_max_threads_after_set"), h.get("cosine_handling")] for h in fix_hdr]))
    lp = sorted(set((r["dataset"], r["index"], r.get("partitions_requested"), r.get("partitions_trained"), r.get("sample_rate"), r.get("partitions_source"), r.get("select_cols")) for r in fix_ys if "lancedb" in r["index"]))
    if lp:
        w(md(["dataset", "index", "partitions requested", "partitions trained", "sample_rate", "count source", "select columns"], [[str(c) for c in x] for x in lp]))
    cw = {}
    for r in fix_ys:
        cw.setdefault((r["dataset"], r["index"]), []).append((r.get("cpu_over_wall"), r.get("os_threads"), r.get("affinity")))
    if cw:
        w(md(["dataset", "index", "cpu/wall min..max over sweep values", "OS threads max", "affinity"],
             [[k[0], k[1], "%s..%s" % (min(v[0] for v in vs if v[0] is not None), max(v[0] for v in vs if v[0] is not None)), max(v[1] for v in vs if v[1] is not None), ",".join(sorted(set(str(v[2]) for v in vs)))]
              for k, vs in sorted(cw.items()) if any(v[0] is not None for v in vs)]))
    bqk = [r for r in fix_rec if r.get("index") == "jvector" and r.get("ctor") == "arm=bq,rerankMode=k"]
    if bqk:
        w("jvector BQ with rerankMode=k (rerankK = k * rerankFactor):\n")
        w(md(["dataset", "rerankFactor", "search params", "recall@10", "p50 us", "p99 us"],
             [[r["dataset"], r["sweep_val"], r.get("jv_search"), "%.4f" % r["recall10"], num(r["p50_us"]), num(r["p99_us"])] for r in bqk]))
    combos = [("ours, M16 efC200 (graph tier default)", "graph", ""), ("ours, M32 efC100", "graph", "M=32,efConstruction=100"),
              ("jvector, M16 efC200", "jvector", "M=16,beamWidth=200"), ("jvector, M32 efC100 (ArcadeDB default)", "jvector", "")]
    if any(r.get("ctor") in ("M=32,efConstruction=100", "M=16,beamWidth=200") for r in rec):
        w("Matched build parameters, p50 / p99 us at the target recall (interp = interpolated between the bracketing sweep points, nearest = nearest config):\n")
        mt = []
        for lab, ix, ct in combos:
            for tg in TARGETS:
                mrow = [lab, tg]
                for ds in DATASETS:
                    pt, interp = point(series(rec, ix, ct, ds), tg)
                    mrow.append("no rows" if not pt else "%.1f / %.1f (%s, recall %.4f)" % (pt["p50"], pt["p99"], "interp" if interp else "nearest", pt["recall"]))
                mt.append(mrow)
        w(md(["config", "target recall"] + DATASETS, mt))

src_mt = {os.path.basename(p): os.path.getmtime(p) for p in glob.glob(os.path.join(SRC, "graph", "*.java"))}
hm = lambda t: datetime.datetime.fromtimestamp(t).strftime("%H:%M:%S")
iso = lambda ts: datetime.datetime.fromisoformat(re.sub(r"(\.\d{6})\d*", r"\1", ts)).timestamp()
newest_graph_name = max(src_mt, key=src_mt.get)
bl = {os.path.basename(q): os.path.getmtime(q) for q in glob.glob(os.path.join(LOGS, "harness-build*.out"))}
suite_mt = os.path.getmtime(os.path.join(SRC, "harness", "suite.sh"))
gst = [l.split(" ")[0] for l in led if " start ownvec-sift128-graph " in l]
gst_t = iso(gst[-1]) if gst else None
jv_mt = max(os.path.getmtime(os.path.join(SRC, "harness", x)) for x in ("JvectorIndex.java", "Bench.java"))
jv_first = min(iso(r["ts"]) for r in rec if r["index"] == "jvector")
fl_first = min(iso(r["ts"]) for r in rec if r["index"] == "flat")
w("- Harness builds and stale classes: the harness classes are a copy compiled by build.sh. Build logs: %s. JvectorIndex.java and Bench.java were last modified at %s, the first jvector row is at %s, so the jvector rows ran current sources of those two. The newest graph source (`%s`) was modified at %s; suite.sh at %s; the sift128 graph job started at %s. %s The flat rows start at %s (after the second build log, %s), consistent with the stale-class kernel bug that failed the first flat attempts with rc=1 (section 4 ledger).\n" % (
    ", ".join("%s %s" % (k, hm(v)) for k, v in sorted(bl.items())), hm(jv_mt), hm(jv_first), newest_graph_name, hm(src_mt[newest_graph_name]), hm(suite_mt), hm(gst_t) if gst_t else "?",
    ("suite.sh predates that start, so its own compile step (its comment says every group starts from the current sources) was in the file when the job began; the compile log of that step goes to /tmp and was not kept, so this is inferred, not observed." if gst_t and suite_mt < gst_t else
     "suite.sh was modified AFTER that job started, so the sift128 graph rows may have run on classes older than the newest graph source: re-run `ownvec-sift128-graph` to settle it (UNCHECKED)."),
    hm(fl_first), hm(max(bl.values()))))
w("- Every figure is one run per config (n=1), untimed; DECISIONS #240 asks for 3 runs per arm at a 2x claim and 5+ at 1.3 to 2x. p99 is over 3000 samples, so it is the 30th worst sample.\n")

# ---------------------------------------------------------------- (4) missing groups
w("## 4. Groups still missing\n")
names = [l.split("|")[0].strip() for l in read_text(os.path.join(SRC, "harness", "queue-lines.txt")).splitlines() if l.strip()]
mqtxt = read_text(os.path.join(BENCH, "MEASURE-QUEUE.txt")).splitlines()
for _arch in sorted(glob.glob(os.path.join(BENCH, "MEASURE-QUEUE.archive-*.txt"))):   # 2026-11-08: finished lines moved by tools/queue_archive.py are still armed (queued) lines
    mqtxt += read_text(_arch).splitlines()
t, missing = [], []
for nm in names:
    m = re.match(r"ownvec-(gt)-(\w+)$", nm) or re.match(r"ownvec-(\w+?)-(jvector|flat|graph|yardstick|ivf|tier)$", nm)
    if m.group(1) == "gt":
        ds, grp = m.group(2), "gt"
    else:
        ds, grp = m.group(1), m.group(2)
    if grp == "gt":
        nrows = len([r for r in gt_all if r.get("cmd") == "gt" and r["dataset"] == ds and r["n"] == N])
    elif grp == "yardstick":
        nrows = len([r for r in ys if r["dataset"] == ds and r["n"] == N])
    else:
        nrows = len([r for r in rec if r["index"] == grp and r["dataset"] == ds and r["n"] == N]) + len([r for r in mixed if r["index"] == grp and r["dataset"] == ds and r["n"] == N])
    mk = [s for s in ("done", "fail", "stale") if os.path.exists(os.path.join(MQ, nm + "." + s))]
    lg = os.path.join(MQ, nm + ".log")
    armed = any(l.startswith(nm + " |") for l in mqtxt)
    ev = [l for l in led if (" start " + nm + " ") in l or (" end " + nm + " ") in l]
    hist = ", ".join(re.sub(r"^\S+T(\d\d:\d\d):\d\d\S* ", r"\1 ", e).replace("start " + nm, "start").replace("end " + nm, "end").replace(" (MEASURE=0 cpus=8-11)", "") for e in ev) or "-"
    if ev and " start " in ev[-1]:
        verdict = "RUNNING now, %d rows so far" % nrows
        missing.append((nm, verdict))
    elif nrows and "done" in mk:
        verdict = "landed"
        if grp == "yardstick":
            sk = [x for x in ys_skips if x["dataset"] == ds]
            if sk:
                verdict = "landed, but %d of its libs have no rows (skip rows: %s)" % (len(sk), ", ".join(x["index"] for x in sk))
                missing.append((nm, "FAISS IVF flat/PQ/SQ8 part: " + ", ".join(x["index"] for x in sk) + " skipped by the `_keep_quant` bug"))
    elif armed and not mk:
        verdict = "queued, not started"
        missing.append((nm, verdict))
    elif not armed:
        verdict = "not in MEASURE-QUEUE.txt"
        missing.append((nm, verdict))
    else:
        verdict = "marker %s but %d rows" % (",".join(mk), nrows)
        missing.append((nm, verdict))
    t.append([nm, nrows, ",".join(mk) or ("log only (%d bytes)" % os.path.getsize(lg) if os.path.exists(lg) else "none"), "yes" if armed else "no", hist, verdict])
w(md(["queue line", "result rows at n=100000", "marker", "armed in MEASURE-QUEUE.txt", "ledger events (KST)", "verdict"], t))
w("Missing or partial, as a list:\n")
for nm, why in missing:
    w("- `%s`: %s" % (nm, why))
w("\nThe tier and ivf groups also have unit-test logs (`logs/tier-test.out`, `logs/ivf-test.out`); those are correctness tests, not result rows, and none of their numbers are in this digest.\n")

with open(OUT, "w") as f:
    f.write("\n".join(L) + "\n")
print("wrote", OUT, "lines", len("\n".join(L).splitlines()))
print("20k chat-table entries disagreeing with the files:", bad)
for r in summary:
    print(" | ".join(str(x) for x in r))
for nm, why in missing:
    print("MISSING", nm, why)
