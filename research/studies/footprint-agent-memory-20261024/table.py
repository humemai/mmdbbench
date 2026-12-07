# REMOVE WHEN: the footprint numbers are in the bindings docs and the disk-overhead issue is filed or dropped (see README).
# python3 table.py [results.jsonl] > table.md : the generated tables (median of the reps; MiB = 2^20 bytes, allocated blocks via st_blocks).
import json, sys, statistics as st, collections, os
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.jsonl")
rows = [json.loads(l) for l in open(path)]
ORDER = ["jvm-default", "jvm-2g", "jvm-512m", "native-default", "native-xms512m", "ladybug", "sqlite"]
cells = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows: cells[(r["arm"], r["n"])][r["mode"]].append(r)
def med(rs, f):
    v = [f(r) for r in rs]; v = [x for x in v if x is not None]
    return round(st.median(v)) if v else None
def mib(d): return None if d is None else d["alloc"] / 2**20
def cat(g):
    if g.endswith(".wal"): return "WAL"
    if "vecgraph" in g: return "vector graph (.vecgraph*)"
    if "lsmvecidx" in g: return "vector index pages (.lsmvecidx)"
    if "umtidx" in g: return "key index (.umtidx)"
    if "edges" in g: return "edge-list buckets (in/out)"
    if g.startswith("REL_"): return "edge records (REL bucket)"
    if g.startswith("Entity_") and g.endswith("bucket"): return "vertex records (Entity bucket)"
    if g in ("sqlite.db", "ladybug.db"): return "single file"
    return "dictionary, schema, stats, other"
def cell_str(x): return "-" if x is None else str(x)
scales = sorted({n for _, n in cells})
print("Median of the reps (n in parentheses = completed load runs). RSS in MiB. `runtime` is what each row printed.\n")
for n in scales:
    print(f"### {n:,} entities, ~{3 * n:,} edges\n")
    print("| arm | runtime | max heap | reps ok | RSS imported | RSS opened (empty) | peak RSS load | RSS after load | RSS after reopen | peak RSS 100 queries | RSS after queries | disk after load (open) | disk after close | disk after queries+close | disk after COMPACT INDEX * | 10 rows / probe is top-1 / any check failed (of queries) |")
    print("|" + "---|" * 16)
    for arm in ORDER:
        c = cells.get((arm, n))
        if not c: continue
        L, Q, C = c.get("load", []), c.get("query", []), c.get("compact", [])
        okL = [r for r in L if r["status"] == "ok"]; okQ = [r for r in Q if r["status"] == "ok"]
        wrong = "%d / %d / %d" % (sum(r.get("q_rows_eq_10", 0) for r in okQ), sum(r.get("q_top1_is_probe", 0) for r in okQ), sum(r.get("q_wrong", 0) for r in okQ)); nq = sum(r.get("queries", 0) for r in okQ)
        rt = (okL or L or Q or C)[0].get("runtime", "?"); rt = rt.split(" (")[0] if rt.startswith("native-isolate") else rt
        status = "" if len(okL) == len(L) and len(okQ) == len(Q) else " **" + "/".join(sorted({r["status"] for r in L + Q if r["status"] != "ok"})) + "**"
        print(f"| {arm}{status} | {rt} | {cell_str(med(L + Q, lambda r: r.get('java_max_heap_mib')))} | {len(okL)} | {cell_str(med(L, lambda r: r.get('rss_import_mib')))} | {cell_str(med(L, lambda r: r.get('rss_open_mib')))} | "
              f"{cell_str(med(L, lambda r: r.get('peak_load_mib')))} | {cell_str(med(L, lambda r: r.get('rss_after_load_mib')))} | {cell_str(med(Q, lambda r: r.get('rss_open_mib')))} | {cell_str(med(Q, lambda r: r.get('peak_query_mib')))} | {cell_str(med(Q, lambda r: r.get('rss_after_query_mib')))} | "
              f"{cell_str(med(L, lambda r: mib(r.get('disk_after_load_open'))))} | {cell_str(med(L, lambda r: mib(r.get('disk_after_close'))))} | {cell_str(med(Q, lambda r: mib(r.get('disk_after_query_close') or r.get('disk_after_query_open'))))} | "
              f"{cell_str(med(C, lambda r: mib(r.get('disk_after_compact'))))} | {wrong} (of {nq}) |")
    print("\nDisk by file kind after the queries and a close (MiB, median of reps; the vector graph is first built by the first query):\n")
    kinds = []
    for arm in ORDER:
        for r in cells.get((arm, n), {}).get("query", []):
            d = r.get("disk_after_query_close") or r.get("disk_after_query_open")
            if d: kinds += [cat(g) for g in d["groups"]]
    kinds = sorted(set(kinds)); print("| kind | " + " | ".join(a for a in ORDER if (a, n) in cells) + " |"); print("|---|" + "---:|" * len([a for a in ORDER if (a, n) in cells]))
    for k in kinds:
        out = []
        for arm in [a for a in ORDER if (a, n) in cells]:
            vals = []
            for r in cells[(arm, n)].get("query", []):
                d = r.get("disk_after_query_close") or r.get("disk_after_query_open")
                if d: vals.append(sum(v for g, v in d["groups"].items() if cat(g) == k) / 2**20)
            out.append(f"{st.median(vals):.1f}" if vals else "-")
        print(f"| {k} | " + " | ".join(out) + " |")
    print("\nRaw payload for scale: vectors alone = %.1f MiB (n x 1024 x 4 B).\n" % (n * 4096 / 2**20))
bad = [r for r in rows if r["status"] != "ok"]
if bad: print("Non-ok phases: " + "; ".join(f"{r['mode']} {r['arm']} n={r['n']} rep={r['rep']} {r['status']} {r.get('error', '')[:120]}" for r in bad))
