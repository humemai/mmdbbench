"""report.py OUTDIR JFR_TOOL N_SMALL N_BIG ROUNDS: where the extra import time per record goes from N_SMALL to N_BIG vertices.

Reads raw/<size>.<arm>.r<round>.json and .meta, the native collector lines of log/<id>.log, and jfr/<id>.jfr. Prints markdown tables and writes
report.json. Every figure comes from those files. A record is a vertex or an edge (6 per vertex). Exit 1 when a cell is missing or unreadable.

Profile rules (fixed in the README text of the pre-registration):
- Samples are jdk.ExecutionSample (period 10 ms) and jdk.NativeMethodSample (20 ms) of the thread `main`, which makes the call, each weighted by
  its period. Garbage collection is not a sampled stack: it is the collectors' time of the call (GarbageCollectorMXBean).
- A sample belongs to the bucket of the leaf-most frame that matches a pattern of BUCKETS, else `other`.
- The vertex phase ends at the first sample with a `loadEdge` frame; everything after it is the edge phase.
- The increase of a bucket is its time per record at N_BIG minus at N_SMALL, same round; its share is that over the increase of the wall time
  per record. A bucket explains the growth when its share is at least 50% in every round.
"""
import collections
import json
import re
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

o = Path(sys.argv[1])
jfr_tool = sys.argv[2]
SMALL, BIG, ROUNDS = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
SIZES = (SMALL, BIG)
ARMS = ("nA", "nB", "jP", "jF")
ARM_NAME = {"nA": "native, default", "nB": "native, -Xms1g", "jP": "JVM wheel", "jF": "JVM wheel, JFR on"}
PERIOD = {"jdk.ExecutionSample": 0.010, "jdk.NativeMethodSample": 0.020}

BUCKETS = [
    ("inflate and text decode", r"^(java\.util\.zip\.|sun\.nio\.cs\.|java\.io\.(InputStreamReader|BufferedReader|BufferedInputStream))"),
    ("JSON parse (gson, JSONObject)", r"^(com\.google\.gson\.|com\.arcadedb\.serializer\.json\.)"),
    ("record conversion (json to properties)", r"^(com\.arcadedb\.integration\.importer\.format\.JsonlImporterFormat\.(json2map|convertFromJSONType|restoreNumberFidelity|loadProperties|remapLinkProperties)"
                                               r"|com\.arcadedb\.schema\.Type\.|com\.arcadedb\.database\.[A-Za-z]*Document\.(fromMap|toMap|set))"),
    ("old id to new id map", r"^com\.arcadedb\.[A-Za-z0-9_.]*(CompressedRID2RIDIndex|CompressedRIDIndex|RID2RIDIndex)"),
    ("index (LSM tree, unique key)", r"^com\.arcadedb\.index\."),
    ("write-ahead log", r"^com\.arcadedb\.engine\.(WALFile|WALException)"),
    ("page cache, page files and flush", r"^com\.arcadedb\.engine\.(PageManager|PageManagerFlushThread|PaginatedComponentFile|CachedPage|ImmutablePage|MutablePage|BasePage|PageId|TransactionManager)"),
    ("transaction and commit", r"^com\.arcadedb\.database\.TransactionContext"),
    ("bucket (record placement in pages)", r"^com\.arcadedb\.engine\.(LocalBucket|Bucket)"),
    ("graph (edge lists)", r"^com\.arcadedb\.graph\."),
]
# the general buckets: only for a sample with no frame of any bucket above anywhere on its stack
GENERAL = [
    ("record serializer and binary buffers", r"^com\.arcadedb\.(serializer\.|database\.Binary)"),
    ("record create and validate (database package)", r"^com\.arcadedb\.database\."),
    ("schema lookups", r"^com\.arcadedb\.schema\."),
    ("importer loop and setup", r"^com\.arcadedb\.integration\."),
    ("other engine code", r"^com\.arcadedb\."),
]
BUCKETS_RE = [(n, re.compile(p)) for n, p in BUCKETS]
GENERAL_RE = [(n, re.compile(p)) for n, p in GENERAL]
problems = []


def pct(x):
    return "n/a" if x is None else f"{100 * x:.0f}%"


def frame_names(ev):
    st = ev.get("stackTrace") or {}
    out = []
    for f in st.get("frames") or []:
        m = f.get("method") or {}
        t = ((m.get("type") or {}).get("name") or "").replace("/", ".")
        out.append(f"{t}.{m.get('name')}")
    return out, bool(st.get("truncated"))


def parse_jfr(path):
    names = "jdk.ExecutionSample,jdk.NativeMethodSample"
    p = subprocess.run([jfr_tool, "print", "--json", "--stack-depth", "128", "--events", names, str(path)], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[:400])
    samples = []
    for e in json.loads(p.stdout)["recording"]["events"]:
        v = e["values"]
        th = v.get("sampledThread") or {}
        name = th.get("javaName") or th.get("osName") or "?"
        stamp = re.sub(r"(\.\d{6})\d+", r"\1", v["startTime"]).replace("Z", "+00:00")
        frames, trunc = frame_names(v)
        samples.append((datetime.fromisoformat(stamp).timestamp(), name, PERIOD[e["type"]], frames, trunc))
    samples.sort()
    return samples


def bucket(frames):
    """(bucket, deciding frame): the frame nearest the top that matches a specific pattern, else the nearest one that matches a general pattern."""
    for tier in (BUCKETS_RE, GENERAL_RE):
        for fr in frames:
            for n, rx in tier:
                if rx.search(fr):
                    return n, fr
    return "other", frames[0] if frames else "?"


cells = {}
for n in SIZES:
    for arm in ARMS:
        for r in range(1, ROUNDS + 1):
            cid = f"{n}.{arm}.r{r}"
            f = o / "raw" / f"{cid}.json"
            if not f.exists():
                problems.append(f"missing cell {cid}")
                continue
            d = json.loads(f.read_text())
            meta = dict(re.findall(r"(\w+)=(\S+)", (o / "raw" / f"{cid}.meta").read_text()))
            log = (o / "log" / f"{cid}.log").read_text(errors="replace")
            if arm.startswith("n"):
                ev = re.findall(r"GC\(\d+\) Pause (\w+) GC \([^)]*\) [\d.]+[KMG]->[\d.]+[KMG] ([\d.]+)ms", log)
                d["gc_s"] = sum(float(ms) for _, ms in ev) / 1000
                d["gc_events"] = len(ev)
                d["gc_full"] = sum(1 for k, _ in ev if k != "Incremental")
                if not ev and arm == "nA":  # with -Xms1g a small size may need no collection at all
                    problems.append(f"{cid}: no collector lines")
            else:
                # the pause collectors only: a "Concurrent" bean counts work that runs beside the importing thread
                pauses = [v for k, v in d["gc"].items() if "Concurrent" not in k]
                d["gc_s"] = sum(v["ms"] for v in pauses) / 1000
                d["gc_events"] = sum(v["count"] for v in pauses)
            d["meta"] = meta
            st = d.get("stats") or {}
            if int(st.get("createdVertices", -1)) != n or int(st.get("createdEdges", -1)) != 5 * n:
                problems.append(f"{cid}: imported {st.get('createdVertices')} vertices and {st.get('createdEdges')} edges")
            cells[(n, arm, r)] = d

print(f"## Cells ({SMALL:,} and {BIG:,} vertices, 5 edges each; one process per cell)")
print()
print("| size | arm | round | import s | collector s | collections | user CPU s | system CPU s | written MB | database MB | peak MiB | core throttle ms | start C |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for (n, arm, r), d in sorted(cells.items()):
    print(f"| {n:,} | {ARM_NAME[arm]} | {r} | {d['wall_s']:.2f} | {d['gc_s']:.2f} | {d['gc_events']} | {d['utime_s']:.2f} | {d['stime_s']:.2f} | "
          f"{d['write_bytes'] / 1e6:.0f} | {d['db_bytes'] / 1e6:.0f} | {d['hwm_mib']:.0f} | {d['meta'].get('core_throttle_ms')} | {d['meta'].get('temp_start_c')} |")
print()


def per_rec(n, x):
    return x / (6 * n) * 1e6


growth = {}
print(f"## Time per record, {BIG:,} against {SMALL:,} vertices (microseconds per record, same round)")
print()
print("| arm | round | wall small | wall big | ratio | outside the collectors: small, big, ratio | collectors: small, big | collectors' share of the increase | system CPU: small, big |")
print("|---|---|---|---|---|---|---|---|---|")
for arm in ARMS:
    for r in range(1, ROUNDS + 1):
        a, b = cells.get((SMALL, arm, r)), cells.get((BIG, arm, r))
        if not a or not b:
            continue
        wa, wb = per_rec(SMALL, a["wall_s"]), per_rec(BIG, b["wall_s"])
        ga, gb = per_rec(SMALL, a["gc_s"]), per_rec(BIG, b["gc_s"])
        sa, sb = per_rec(SMALL, a["stime_s"]), per_rec(BIG, b["stime_s"])
        share = (gb - ga) / (wb - wa) if wb != wa else None
        growth[(arm, r)] = {"wall_small": wa, "wall_big": wb, "ratio": wb / wa, "gc_small": ga, "gc_big": gb, "nongc_ratio": (wb - gb) / (wa - ga),
                            "gc_share_of_increase": share, "sys_small": sa, "sys_big": sb}
        print(f"| {ARM_NAME[arm]} | {r} | {wa:.2f} | {wb:.2f} | {wb / wa:.3f} | {wa - ga:.2f}, {wb - gb:.2f}, {(wb - gb) / (wa - ga):.3f} | {ga:.2f}, {gb:.2f} | "
              f"{pct(share)} | {sa:.2f}, {sb:.2f} |")
print()
jvm_ratios = [g["ratio"] for (arm, _), g in growth.items() if arm in ("jP", "jF")]
jvm_grows = bool(jvm_ratios) and min(jvm_ratios) >= 1.15
print(f"Gate for reading the JVM profile as a profile of the growth (every JVM ratio at least 1.15): {'met' if jvm_grows else 'NOT met'} "
      f"(JVM ratios {', '.join(f'{x:.3f}' for x in jvm_ratios)}).")
over = []
for n in SIZES:
    for r in range(1, ROUNDS + 1):
        p, f = cells.get((n, "jP", r)), cells.get((n, "jF", r))
        if p and f:
            over.append(f"{n:,} round {r}: {f['wall_s'] / p['wall_s']:.3f}")
print(f"JFR on over JFR off, import time: {'; '.join(over)}.")
print()

# the profiles
prof = {}
for n in SIZES:
    for r in range(1, ROUNDS + 1):
        cid = f"{n}.jF.r{r}"
        d = cells.get((n, "jF", r))
        path = o / "jfr" / f"{cid}.jfr"
        if not d or not path.exists():
            problems.append(f"no recording {cid}")
            continue
        s = parse_jfr(path)
        main = [x for x in s if x[1] == "main"]
        if not main:
            problems.append(f"{cid}: no samples of thread main (threads: {sorted(set(x[1] for x in s))})")
            continue
        edge_t = next((x[0] for x in main if any(fr.endswith(".loadEdge") for fr in x[3])), None)
        if edge_t is None:
            problems.append(f"{cid}: no loadEdge sample")
            continue
        t0, t1 = main[0][0], main[-1][0]
        buckets = collections.defaultdict(float)
        phase_b = collections.defaultdict(float)
        incl = collections.defaultdict(float)
        selfw = collections.defaultdict(float)
        decided = collections.defaultdict(float)
        for t, _, w, frames, trunc in main:
            ph = "edge" if t >= edge_t else "vertex"
            b, fr_b = bucket(frames)
            decided[(b, fr_b)] += w
            buckets[b] += w
            phase_b[(ph, b)] += w
            if frames:
                selfw[(ph, frames[0])] += w
            for fr in set(frames):
                if fr.startswith("com.arcadedb."):
                    incl[fr] += w
        others = collections.defaultdict(float)
        for x in s:
            if x[1] != "main":
                others[x[1]] += x[2]
        total_main = sum(w for _, _, w, _, _ in main)
        prof[(n, r)] = {"buckets": dict(buckets), "phase_b": dict(phase_b), "incl": dict(incl), "self": dict(selfw), "others": dict(others), "decided": dict(decided),
                        "sampled_s": total_main, "vertex_s": edge_t - t0, "edge_s": t1 - edge_t, "truncated": sum(1 for x in main if x[4]), "n_main": len(main)}

print("## JFR recordings: coverage and phases")
print()
print("| size | round | samples of main | their weighted time s | collectors s | import s | (samples + collectors) / import | vertex phase s | edge phase s | us per vertex, vertex phase | us per edge, edge phase | truncated stacks | other threads, weighted s |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for (n, r), p in sorted(prof.items()):
    d = cells[(n, "jF", r)]
    oth = ", ".join(f"{k} {v:.1f}" for k, v in sorted(p["others"].items(), key=lambda kv: -kv[1])[:4]) or "none"
    print(f"| {n:,} | {r} | {p['n_main']} | {p['sampled_s']:.1f} | {d['gc_s']:.2f} | {d['wall_s']:.1f} | {(p['sampled_s'] + d['gc_s']) / d['wall_s']:.2f} | "
          f"{p['vertex_s']:.1f} | {p['edge_s']:.1f} | {p['vertex_s'] / n * 1e6:.1f} | {p['edge_s'] / (5 * n) * 1e6:.1f} | {p['truncated']} | {oth} |")
print()

explains = {}
rounds = [r for r in range(1, ROUNDS + 1) if (SMALL, r) in prof and (BIG, r) in prof]
if rounds:
    names = [n for n, _ in BUCKETS + GENERAL] + ["other"]
    print("## Where the increase per record goes (JVM wheel with JFR; microseconds per record over the whole import; thread main plus collectors)")
    print()
    head = "| bucket | " + " | ".join(f"small r{r} | big r{r} | increase r{r} | share r{r}" for r in rounds) + " |"
    print(head)
    print("|---|" + "---|" * (4 * len(rounds)))
    rows = []
    for name in names + ["collectors (not sampled)", "not covered by samples or collectors", "wall"]:
        vals, shares = [], []
        for r in rounds:
            def value(n):
                d, p = cells[(n, "jF", r)], prof[(n, r)]
                if name == "collectors (not sampled)":
                    return per_rec(n, d["gc_s"])
                if name == "wall":
                    return per_rec(n, d["wall_s"])
                if name == "not covered by samples or collectors":
                    return per_rec(n, d["wall_s"] - d["gc_s"] - p["sampled_s"])
                return per_rec(n, p["buckets"].get(name, 0.0))
            a, b = value(SMALL), value(BIG)
            wall_inc = per_rec(BIG, cells[(BIG, "jF", r)]["wall_s"]) - per_rec(SMALL, cells[(SMALL, "jF", r)]["wall_s"])
            share = (b - a) / wall_inc if wall_inc else None
            shares.append(share)
            vals.append(f"{a:.2f} | {b:.2f} | {b - a:+.2f} | {pct(share)}")
        explains[name] = shares
        rows.append((statistics.mean([s for s in shares if s is not None] or [0]), name, vals))
    for _, name, vals in sorted(rows, key=lambda x: (x[1] == "wall", -x[0])):
        print(f"| {name} | " + " | ".join(vals) + " |")
    print()
    winners = [n for n, s in explains.items() if n not in ("wall", "not covered by samples or collectors") and s and all(x is not None and x >= 0.5 for x in s)]
    print("Buckets that explain the growth (share at least 50% in every round): " + (", ".join(winners) if winners else "none") + ".")
    print()
    for ph, per, label in (("vertex", 1, "vertex"), ("edge", 5, "edge")):
        print(f"## {label.capitalize()} phase: sampled time of thread main per {label}, microseconds (mean of {len(rounds)} round(s))")
        print()
        print(f"| bucket | {SMALL:,} | {BIG:,} | increase |")
        print("|---|---|---|---|")
        rows = []
        for name in names:
            a = statistics.mean(prof[(SMALL, r)]["phase_b"].get((ph, name), 0.0) / (per * SMALL) * 1e6 for r in rounds)
            b = statistics.mean(prof[(BIG, r)]["phase_b"].get((ph, name), 0.0) / (per * BIG) * 1e6 for r in rounds)
            rows.append((b - a, name, a, b))
        for inc, name, a, b in sorted(rows, reverse=True):
            print(f"| {name} | {a:.2f} | {b:.2f} | {inc:+.2f} |")
        print()
    print("## The frames that decided the bucket, by increase per record (mean over rounds; the three largest of each bucket; information)")
    print()
    print(f"| bucket | frame | us per record {SMALL:,} | {BIG:,} | increase |")
    print("|---|---|---|---|---|")
    keys = set()
    for r in rounds:
        keys |= set(prof[(SMALL, r)]["decided"]) | set(prof[(BIG, r)]["decided"])
    per_bucket = collections.defaultdict(list)
    for k in keys:
        a = statistics.mean(per_rec(SMALL, prof[(SMALL, r)]["decided"].get(k, 0.0)) for r in rounds)
        b = statistics.mean(per_rec(BIG, prof[(BIG, r)]["decided"].get(k, 0.0)) for r in rounds)
        per_bucket[k[0]].append((b - a, k[1], a, b))
    for name in sorted(per_bucket, key=lambda n: -sum(x[0] for x in per_bucket[n])):
        for inc, fr, a, b in sorted(per_bucket[name], reverse=True)[:3]:
            print(f"| {name} | `{fr.replace('com.arcadedb.', '')}` | {a:.2f} | {b:.2f} | {inc:+.2f} |")
    print()
    print("## Engine methods by increase per record (inclusive: the method is anywhere on the stack; mean over rounds; information)")
    print()
    keys = set()
    for r in rounds:
        keys |= set(prof[(SMALL, r)]["incl"]) | set(prof[(BIG, r)]["incl"])
    rows = []
    for k in keys:
        a = statistics.mean(per_rec(SMALL, prof[(SMALL, r)]["incl"].get(k, 0.0)) for r in rounds)
        b = statistics.mean(per_rec(BIG, prof[(BIG, r)]["incl"].get(k, 0.0)) for r in rounds)
        rows.append((b - a, k, a, b))
    print(f"| method | us per record {SMALL:,} | {BIG:,} | increase |")
    print("|---|---|---|---|")
    for inc, k, a, b in sorted(rows, reverse=True)[:30]:
        print(f"| `{k.replace('com.arcadedb.', '')}` | {a:.2f} | {b:.2f} | {inc:+.2f} |")
    print()
    print("## Leaf frames by increase per record (where the sample was; mean over rounds; information)")
    print()
    keys = set()
    for r in rounds:
        keys |= set(k for _, k in prof[(SMALL, r)]["self"]) | set(k for _, k in prof[(BIG, r)]["self"])
    rows = []
    for k in keys:
        a = statistics.mean(per_rec(SMALL, sum(prof[(SMALL, r)]["self"].get((ph, k), 0.0) for ph in ("vertex", "edge"))) for r in rounds)
        b = statistics.mean(per_rec(BIG, sum(prof[(BIG, r)]["self"].get((ph, k), 0.0) for ph in ("vertex", "edge"))) for r in rounds)
        rows.append((b - a, k, a, b))
    print(f"| frame | us per record {SMALL:,} | {BIG:,} | increase |")
    print("|---|---|---|---|")
    for inc, k, a, b in sorted(rows, reverse=True)[:20]:
        print(f"| `{k}` | {a:.2f} | {b:.2f} | {inc:+.2f} |")
    print()

(o / "report.json").write_text(json.dumps({"growth": {f"{a}.r{r}": g for (a, r), g in growth.items()}, "jvm_gate_met": jvm_grows, "explains": explains,
                                           "profiles": {f"{n}.r{r}": {k: (v if k not in ("phase_b", "self", "decided") else {"|".join(kk): vv for kk, vv in v.items()}) for k, v in p.items()}
                                                        for (n, r), p in prof.items()},
                                           "problems": problems}, indent=1))
print("PROBLEMS: " + ("none" if not problems else "; ".join(problems)))
sys.exit(1 if problems else 0)
