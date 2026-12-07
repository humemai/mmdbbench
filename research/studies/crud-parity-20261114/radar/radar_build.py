"""Weakness radar: tidy table + ranks from the paper-2611 result rows.

Clean-rep rule (written before looking at values): a row is clean for a metric when rc == 0, no error string, oom_killed is
falsy, and the metric's own `<q>_censored` flag (when the row has one) is falsy. A slow rep is never dropped for being slow.
Latest row per (arm, cell, rep) wins (by ts_utc), the harness's canonical-row rule.
THIN: an arm with fewer than 2 clean reps of a metric in a cell is listed and not ranked.
"""
import csv, json, re, statistics as st, collections, sys, os

SP = "/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/"
CENSOR_OK = os.environ.get("INCLUDE_CENSORED") == "1"  # R2: keep budget-truncated reps (loop hit its budget, p50 of completed iterations)
OUT = SP + "radar/" + ("r2_" if CENSOR_OK else "")
SRC = {
    "peers": SP + "mini/livres/runs_page_e85469273_2611.jsonl",
    "jvm": SP + "agent-reps/fresh/runs_fourarm-wt_jvm.jsonl",
    "jvm_cu": SP + "agent-reps/fresh/runs_fourarm-catchup-wt_jvm.jsonl",
    "nat": SP + "agent-reps/fresh/runs_fourarm-wt_native.jsonl",
    "nat_cu": SP + "agent-reps/fresh/runs_fourarm-catchup-wt_native.jsonl",
    "post2_jvm": SP + "cell-paths/rows/post2_jvm.jsonl",
    "post2_nat": SP + "cell-paths/rows/post2_native.jsonl",
}
EXCL = json.load(open("$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments/excluded_windows.json"))["windows"]


def L(f):
    return [json.loads(l) for l in open(f) if l.strip()]


def excluded(ts):
    return any(w["from"] <= (ts or "") < w["to"] for w in EXCL)


LOWER = [re.compile(p) for p in (r"^(?!cold_|warm_|ef\d+_|mutate_).*_p50_ms$", r"^(q\d+|top_parts|ship_mode|by_month)_ms$", r"^(build|ingest|index)_s$")]
HIGHER = [re.compile(p) for p in (r"^oltp_ops_per_s$", r"^qps$")]


def direction(m):
    if any(p.match(m) for p in LOWER):
        return "lower"
    if any(p.match(m) for p in HIGHER):
        return "higher"
    return None


def censor_flag(m):
    base = re.sub(r"_p50_ms$|_ms$", "", m)
    return base + "_censored"


DIG = collections.defaultdict(set)
rows = []  # (arm, ranked, src, row)
for key in ("peers",):
    for r in L(SRC[key]):
        rows.append((r["backend"], True, "peers", r))
for chain, files in (("jvm", ("jvm", "jvm_cu")), ("nat", ("nat", "nat_cu"))):
    for k in files:
        for r in L(SRC[k]):
            b = r.get("backend", "")
            if not b.startswith("arcadedb") or b == "arcadedb_imgdefaults_server" or r.get("backend_arm") == "nogav":
                continue
            if r.get("arcadedb_client_wire") == "pgwire":
                continue
            if b.endswith("_server"):
                cl = r.get("arcadedb_http_client", "") or ""
                if cl.startswith("lean_http"):
                    arm, ranked = f"adb_{chain}_srv", True
                elif cl.startswith("arcadedb-driver"):
                    arm, ranked = f"adb_{chain}_srv_official", False
                else:
                    arm, ranked = f"adb_{chain}_srv_other", False
            else:
                arm, ranked = f"adb_{chain}_emb", True
            rows.append((arm, ranked, "base26.11.1", r))
post2 = []
for chain in ("jvm", "nat"):
    for r in L(SRC["post2_" + chain]):
        post2.append((f"adb_{chain}_emb", True, "post2", r))


def cellkey(r, dc=None):
    return (r.get("lane"), r.get("scale"), r.get("workload"), dc or r.get("durability_class"))


# expand rows of engines with no durability knob into both classes (the page prints one number in both columns)
def expand(item):
    arm, ranked, src, r = item
    if r.get("durability_no_setting"):
        return [(arm, ranked, src, r, "relaxed"), (arm, ranked, src, r, "strict")]
    return [(arm, ranked, src, r, r.get("durability_class"))]


allrows = []
for it in rows + post2:
    allrows.extend(expand(it))

# post2 override for embedded arms: where post2 has any row for (arm, cell), the base rows of that (arm, cell) are dropped
p2cells = {(a, cellkey(r, dc)) for a, rk, s, r, dc in allrows if s == "post2"}
# post2 rows hold the load phase only (cell-paths.md section 5): post2 values replace the base values of the load metrics
# (build_s, ingest_s, index_s) of that arm and cell; every other metric keeps the base rows.
P2_METRICS = {"build_s", "ingest_s", "index_s"}
kept = [(a + "#p2" if s == "post2" else a, rk, s, r, dc) for a, rk, s, r, dc in allrows]

# latest row per (arm, cell, rep)
latest = {}
for arm, ranked, src, r, dc in kept:
    if excluded(r.get("ts_utc")):
        continue
    k = (arm, cellkey(r, dc), r.get("rep"))
    if k not in latest or (r.get("ts_utc") or "") >= (latest[k][3].get("ts_utc") or ""):
        latest[k] = (arm, ranked, src, r, dc)


def collect_digests(arm, cell, r):
    for k, v in r.items():
        if k.startswith("res_") and k.endswith("_digest") and v:
            DIG[(cell, k[4:-7], arm[:-3] if arm.endswith("#p2") else arm)].add(str(v))


def row_ok(r):
    return r.get("rc") == 0 and not r.get("error") and not r.get("oom_killed")


tidy = collections.defaultdict(lambda: {"vals": [], "seen": 0, "ranked": True, "src": set(), "reps": []})
for (arm, cell, rep), (a, ranked, src, r, dc) in latest.items():
    if row_ok(r):
        collect_digests(arm, cell, r)
    for m, v in r.items():
        d = direction(m)
        if d is None or isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        t = tidy[(cell, m, arm)]
        t["ranked"] = ranked
        t["src"].add(src)
        t["seen"] += 1
        t["dir"] = d
        if row_ok(r) and (CENSOR_OK or not r.get(censor_flag(m))) and v > 0:
            if r.get(censor_flag(m)):
                t["trunc"] = t.get("trunc", 0) + 1
            t["vals"].append(v)
            t["reps"].append(rep)
    # aux: recall
    if row_ok(r) and isinstance(r.get("recall_at_10"), (int, float)):
        tidy[(cell, "recall_at_10", arm)]["vals"].append(r["recall_at_10"])
        tidy[(cell, "recall_at_10", arm)]["dir"] = "aux"
        tidy[(cell, "recall_at_10", arm)]["seen"] += 1
        tidy[(cell, "recall_at_10", arm)]["ranked"] = False

# merge post2 load-metric values over the base ones
for (cell, m, arm) in [k for k in list(tidy) if k[2].endswith("#p2")]:
    t = tidy.pop((cell, m, arm))
    if m in P2_METRICS and t["vals"]:
        t["src"] = {"post2"}
        tidy[(cell, m, arm[:-3])] = t
tidy = collections.defaultdict(lambda: {"vals": [], "seen": 0, "ranked": True, "src": set(), "reps": []}, tidy)

with open(OUT + "tidy.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["lane", "scale", "workload", "durability_class", "metric", "direction", "arm", "n_clean", "n_rows", "median", "min", "max", "reps", "src"])
    for (cell, m, arm), t in sorted(tidy.items(), key=str):
        v = t["vals"]
        w.writerow([*cell, m, t.get("dir"), arm, len(v), t["seen"], f"{st.median(v):.6g}" if v else "", f"{min(v):.6g}" if v else "", f"{max(v):.6g}" if v else "", ";".join(map(str, t["reps"])), "+".join(sorted(t["src"]))])

# ranking
bycm = collections.defaultdict(dict)
for (cell, m, arm), t in tidy.items():
    if t.get("dir") in ("lower", "higher"):
        bycm[(cell, m)][arm] = t
rank_rows, thin_rows, a2a_rows = [], [], []
for (cell, m), arms in sorted(bycm.items(), key=str):
    d = next(iter(arms.values()))["dir"]
    sign = 1 if d == "lower" else -1
    adb = {a: t for a, t in arms.items() if a.startswith("adb_") and t["ranked"]}
    peers = {a: t for a, t in arms.items() if not a.startswith("adb_")}
    valid = lambda t: len(t["vals"]) >= 2
    adbv = {a: st.median(t["vals"]) for a, t in adb.items() if valid(t)}
    peerv = {a: st.median(t["vals"]) for a, t in peers.items() if valid(t)}
    for a, t in list(adb.items()) + list(peers.items()):
        if not valid(t):
            thin_rows.append((*cell, m, a, len(t["vals"]), t["seen"], f"{st.median(t['vals']):.6g}" if t["vals"] else ""))
    if not peers:
        continue
    if not adbv or not peerv:
        continue
    best_adb = min(adbv, key=lambda a: sign * adbv[a])
    best_peer = min(peerv, key=lambda a: sign * peerv[a])
    av, pv = adbv[best_adb], peerv[best_peer]
    ratio = av / pv if d == "lower" else pv / av
    better = [p for p, v in peerv.items() if sign * v < sign * av]
    rank = 1 + len(better)
    n_eng = 1 + len(peerv)
    # THIN peers that would beat the best ADB arm
    thin_better = []
    for p, t in peers.items():
        if not valid(t) and t["vals"]:
            pm = st.median(t["vals"])
            if sign * pm < sign * av:
                thin_better.append(f"{p}(n{len(t['vals'])})")
    # rep spread of the best ADB arm and best peer; cold-rep flag (rep1 is the max and max/min > 1.5)
    def spread(t):
        v = t["vals"]
        return max(v) / min(v) if v and min(v) > 0 else None
    ta, tp = adb[best_adb], peers[best_peer]
    cold = ""
    for nm, t in (("adb", ta), ("peer", tp)):
        if t["reps"] and len(t["vals"]) >= 2 and t["reps"][0] == 1 and t["vals"][0] == max(t["vals"]) and spread(t) and spread(t) > 1.5:
            cold += nm + "-rep1-slow "
    # recall columns for l3d
    rec_a = rec_p = ""
    ra = tidy.get((cell, "recall_at_10", best_adb)); rp = tidy.get((cell, "recall_at_10", best_peer))
    if ra and ra["vals"]:
        rec_a = f"{st.median(ra['vals']):.3f}"
    if rp and rp["vals"]:
        rec_p = f"{st.median(rp['vals']):.3f}"
    dg = ""
    mb = re.sub(r"_p50_ms$|_ms$", "", m)
    da, dp = DIG.get((cell, mb, best_adb)), DIG.get((cell, mb, best_peer))
    if da and dp:
        dg = "digest-match" if da & dp else "digest-DIFF"
    rank_rows.append(dict(digest=dg, lane=cell[0], scale=cell[1], workload=cell[2], dclass=cell[3], metric=m, dir=d, n_engines=n_eng, adb_rank=rank, adb_arm=best_adb,
                          adb_val=av, adb_n=len(ta["vals"]), peer=best_peer, peer_val=pv, peer_n=len(tp["vals"]), ratio=ratio,
                          adb_spread=spread(ta), peer_spread=spread(tp), flags=cold.strip(), thin_peer_better=",".join(thin_better),
                          rec_adb=rec_a, rec_peer=rec_p, adb_all={a: round(v, 6) for a, v in adbv.items()}, nbetter=len(better), adb_trunc=ta.get("trunc", 0), peer_trunc=tp.get("trunc", 0)))
    # ADB arm vs ADB arm
    if len(adbv) >= 2:
        arms_sorted = sorted(adbv, key=lambda a: sign * adbv[a])
        b = arms_sorted[0]
        for o in arms_sorted[1:]:
            r2 = adbv[o] / adbv[b] if d == "lower" else adbv[b] / adbv[o]
            a2a_rows.append(dict(lane=cell[0], scale=cell[1], workload=cell[2], dclass=cell[3], metric=m, dir=d, best=b, best_val=adbv[b], other=o, other_val=adbv[o], ratio=r2))

with open(OUT + "rank.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[k for k in rank_rows[0].keys() if k != "adb_all"] + ["adb_all"])
    w.writeheader()
    for r in rank_rows:
        r = dict(r)
        r["adb_all"] = json.dumps(r["adb_all"])
        w.writerow(r)
with open(OUT + "thin.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["lane", "scale", "workload", "dclass", "metric", "arm", "n_clean", "n_rows", "median_of_clean"])
    w.writerows(thin_rows)
with open(OUT + "adb_vs_adb.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(a2a_rows[0].keys()))
    w.writeheader()
    w.writerows(a2a_rows)
json.dump({"n_tidy": len(tidy), "n_rank": len(rank_rows), "n_thin": len(thin_rows), "n_a2a": len(a2a_rows), "post2_cells": len(p2cells), "rows_latest": len(latest)}, open(OUT + "counts.json", "w"))
print(json.dumps({"n_tidy": len(tidy), "n_rank": len(rank_rows), "n_thin": len(thin_rows), "n_a2a": len(a2a_rows), "post2_cells": len(p2cells), "rows_latest": len(latest)}))
print("arms:", sorted({a for (_, _, a) in tidy}))
