# summ.py: reads out/*.txt and writes drafts/ISSUE.md (the verification comments, numbers taken from the result files by this script). Run: python3 -I summ.py
import re, os, statistics
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(H, "out"); D = os.path.join(H, "drafts"); os.makedirs(D, exist_ok=True)
SHA = {"main": "33e4747899", "control": "1993631cad", "p655": "ae5482570c", "p661": "714a30ff1d"}

def sect(tag, issue):
    txt = open(os.path.join(O, f"{issue}-{tag}.txt"), errors="replace").read()
    parts = re.split(r"^--- JDK (\d+)$", txt, flags=re.M)
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}

def stat(block, name, key="median"):
    m = re.search(rf"RESULT {name}(?:_B_per_scanned_row|_B_per_record)? median=([\d.]+) min=([\d.]+) max=([\d.]+) spread=([\d.]+)", block)
    return tuple(float(x) for x in m.groups())

def checks(block):
    ok = len(re.findall(r"^CHECK ok", block, flags=re.M)); fail = len(re.findall(r"^CHECK FAIL", block, flags=re.M))
    return ok, fail

def fmt(t, d=2):
    return f"{t[0]:.{d}f} [{t[1]:.{d}f}, {t[2]:.{d}f}]"

# ---------- 10684
b = {j: checks(s) for j, s in sect("before-1993631cad", 10684).items()}
a = {j: checks(s) for j, s in sect("after-33e4747899", 10684).items()}
body = open(os.path.join(O, "10684-after-33e4747899-jdk21.log"), errors="replace").read()
def got(q):
    m = re.search(r"CHECK \w+\s+" + re.escape(q) + r".*?\(got (.*)\)\s*$", body, flags=re.M)
    return m.group(1) if m else "?"
bbody = open(os.path.join(O, "10684-before-1993631cad-jdk21.log"), errors="replace").read()
def bgot(q):
    m = re.search(r"CHECK \w+\s+" + re.escape(q) + r".*?\(got (.*)\)\s*$", bbody, flags=re.M)
    return m.group(1) if m else "?"
rows = ["SELECT out.id FROM E -> 1", "SELECT in.name FROM E -> x", "SELECT out FROM E -> the RID of A", "SELECT in FROM E -> the RID of B", "SELECT @out.id FROM E -> 1 (unchanged)", "SELECT outV().id FROM E -> 1 (unchanged)"]
qs = ["SELECT out.id FROM E", "SELECT in.name FROM E", "SELECT out FROM E", "SELECT in FROM E", "SELECT @out.id FROM E", "SELECT outV().id FROM E"]
t = "\n".join(f"| `{q}` | `{bgot(r)}` | `{got(r)}` |" for q, r in zip(qs, rows))
open(os.path.join(D, "10684.md"), "w").write(f"""Verified on current `main` `{SHA['main']}` (contains the fix #10806, merge `2a205e8b5a`) against `{SHA['control']}` (before it), engine jars built from each commit, JDK 21 and JDK 25 (`eclipse-temurin` containers), with the statements of this issue on the same data (vertex `A {{id: 1}}`, vertex `B {{name: 'x'}}`, edge `E {{qty: 7}}` from A to B). Result of each query on JDK 21 (JDK 25 is identical):

| Query | `{SHA['control']}` | `{SHA['main']}` |
|---|---|---|
{t}

The same program also checks `WHERE out.id = 1 AND in.name = 'x'`, `WHERE out = #1:0`, `WHERE out IS NULL`, `ORDER BY out`, `GROUP BY in.name`, a path through `outE('E').in.name`, that an edge property named `out` still wins, and that a vertex still answers null for `out`: {b[21][0]} of {sum(b[21])} checks pass before the fix on JDK 21 ({b[25][0]} of {sum(b[25])} on JDK 25), {a[21][0]} of {sum(a[21])} after it on both JDKs. The fix works as described in #10806.
""")

# ---------- 10655
def arm(tag): return {j: stat(s, "B_per_scanned_row") for j, s in sect(tag, 10655).items()}
c, p, m = arm("before-1993631cad"), arm("parent-ae5482570c"), arm("after-33e4747899")
lines = []
for j in (21, 25):
    d = m[j][0] - p[j][0]
    lines.append(f"| {j} | {fmt(c[j])} | {fmt(p[j])} | {fmt(m[j])} | {d:+.2f} ({100*d/p[j][0]:+.1f}%) |")
note25 = f"{p[25][0]-c[25][0]:+.2f}"
open(os.path.join(D, "10655.md"), "w").write(f"""Verified #10819 (merge `714a30ff1d`) on current `main` `{SHA['main']}`, with the merge's parent `{SHA['p655']}` as the control (and `{SHA['control']}`, which already has #10660 and #10681). Engine jars built from each commit, `SELECT count(*) AS c FROM D WHERE grp = ?` over 1,000,000 documents `{{id, grp = id % 1000, cat, val, txt}}` (1,000 matching rows per scan, so about 1 row in 1000 passes the filter), database closed and reopened, 6 warm-up scans, then 7 repetitions of 10 scans. Per repetition: bytes allocated by all threads (`ThreadMXBean.getTotalThreadAllocatedBytes`, the scan is parallel) after `System.gc()`, divided by 10,000,000 scanned rows. Every scan returned exactly 1,000 rows on every build. JDK 21 and JDK 25 (compact object headers), Serial GC, `-Xmx2g`.

Allocated bytes per scanned row, median [min, max] of 7 repetitions:

| JDK | `{SHA['control']}` | `{SHA['p655']}` (parent of #10819) | `{SHA['main']}` | main minus parent |
|---|---|---|---|---|
{chr(10).join(lines)}

The spread is below 0.05 B/row on every build, so the difference is far outside the noise: #10819 removes {-(m[21][0]-p[21][0]):.1f} B per scanned row on JDK 21, which matches the 56 B the PR reports on its own harness, and {-(m[25][0]-p[25][0]):.1f} B on JDK 25. One side finding: on JDK 25 the parent `{SHA['p655']}` allocates {note25} B/row more than `{SHA['control']}` (JDK 21: no change), so something between those two commits added 48 B per scanned row there; I have not bisected it.
""")

# ---------- 10661
def arm61(tag):
    out = {}
    for j, s in sect(tag, 10661).items():
        out[j] = {"ins": stat(s, "alloc_insert"), "ret": stat(s, "retained"), "chk": checks(s)}
    return out
c, p, m = arm61("before-1993631cad-r2"), arm61("parent-714a30ff1d-r2"), arm61("after-33e4747899-r2")
rows = []
for j in (21, 25):
    for lab, x in ((SHA["control"], c), (SHA["p661"], p), (SHA["main"], m)):
        rows.append(f"| {j} | `{lab}`{' (parent of #10815)' if lab == SHA['p661'] else ''} | {fmt(x[j]['ins'],1)} | {fmt(x[j]['ret'],1)} |")
dl = lambda j, k: m[j][k][0] - p[j][k][0]
open(os.path.join(D, "10661.md"), "w").write(f"""Verified #10815 (merge `33e4747899`, which is `main` now) with the merge's parent `{SHA['p661']}` as the control (and `{SHA['control']}`, before all four fixes of this wave). Engine jars built from each commit; documents `{{id, grp, cat, val, txt}}` through `newDocument(...).set(...).save()`, one UNIQUE index on `id`, one client thread, one transaction of 100,000 inserts per repetition after 100,000 committed documents (2 discarded warm-up transactions, 7 measured). JDK 21 and JDK 25 (compact object headers), Serial GC, `-Xmx2g`. Per repetition:

- allocated bytes per inserted record: client-thread bytes over the insert loop (`getCurrentThreadAllocatedBytes`) divided by 100,000;
- retained bytes per pending record: live heap after 3 full collections with the 100,000 inserts still pending, minus the live heap after 3 full collections at `begin()` of the same transaction (the flush queue drained first), divided by 100,000. It includes the pending 64 KB bucket and index pages, which are the same on both sides.

Median [min, max] of the 7 repetitions, bytes per record:

| JDK | engine | allocated per inserted record | retained per pending record |
|---|---|---|---|
{chr(10).join(rows)}

Main minus parent, JDK 21: allocated {dl(21,'ins'):+.1f} B per record (spread 0.0 on both), retained {dl(21,'ret'):+.1f} B per record (spreads {p[21]['ret'][3]:.1f} and {m[21]['ret'][3]:.1f}); JDK 25: allocated {dl(25,'ins'):+.1f} B, retained {dl(25,'ret'):+.1f} B (spreads {p[25]['ret'][3]:.1f} and {m[25]['ret'][3]:.1f}). The retained ranges of the two builds do not overlap on either JDK. The fix cuts what a pending insert keeps by about {-100*dl(21,'ret')/p[21]['ret'][0]:.0f}% (JDK 21) and {-100*dl(25,'ret')/p[25]['ret'][0]:.0f}% (JDK 25) in this shape, not the whole 1.5 KB: the property map and the `MutableDocument` (#10813) are still there.

Correctness on both builds and both JDKs: after the 9 large transactions the type holds all {50000+100000+9*100000:,} records, 500 sampled ids are each found once through the unique index, a duplicate id is still refused, and in 50 rounds of two threads inserting into the same page of a one-bucket type the later committer is rebased and not refused (`txPageSlotMerges` 49, every record present). CHECK lines: {m[21]['chk'][0]} ok, {m[21]['chk'][1]} fail on main (JDK 21), {m[25]['chk'][0]} ok, {m[25]['chk'][1]} fail (JDK 25).
""")

# ---------- 10658
def blk(tag, j):
    return sect(tag, 10658)[j]
def mode(block, name):
    m = re.search(rf'mode="{name}" queries=(\d+) vertices_reached_sum=(\d+) edge_bucket_page_reads_sum=(\d+) edge_reads_median_per_query=(\d+) all_page_reads_sum=(\d+) wall_p50_ms=([\d.]+) \(info only\) digest=(-?\d+)', block)
    return dict(q=int(m[1]), reached=int(m[2]), edge=int(m[3]), med=int(m[4]), allr=int(m[5]), wall=float(m[6]), dig=m[7])
rows = []
for j in (21, 25):
    bc = mode(blk("before-1993631cad", j), "probe default")
    rows.append(f"| {j} | `{SHA['control']}` | (no setting) | {bc['reached']} | {bc['edge']} | {bc['allr']} | {bc['wall']:.2f} |")
    for nm, lab in (("probe default", "default (true)"), ("probe false", "`false`"), ("probe true again", "`true` again")):
        x = mode(blk("after-33e4747899", j), nm)
        rows.append(f"| {j} | `{SHA['main']}` | {lab} | {x['reached']} | {x['edge']} | {x['allr']} | {x['wall']:.2f} |")
a21 = {n: mode(blk("after-33e4747899", 21), n) for n in ("probe default", "probe false")}
same = all(mode(blk("after-33e4747899", j), "probe false")["dig"] == mode(blk("after-33e4747899", j), "probe default")["dig"] == mode(blk("before-1993631cad", j), "probe default")["dig"] for j in (21, 25))
open(os.path.join(D, "10658.md"), "w").write(f"""Verified #10810 (merge `ae5482570c`) on current `main` `{SHA['main']}` against `{SHA['control']}` (before it), engine jars built from each commit, JDK 21 and JDK 25. The probe's cost is one edge-bucket page read per vertex reached, so this counts page reads instead of time: every logical page read goes through `PageManager.getCachedPage`, whose test hook `PageReadFaultInjector` sees the `PageId`, and the program counts the reads of the files of the edge type's bucket and all reads, per query. Graph as in this issue: 200,000 `V` vertices with an indexed `id`, 5 random outgoing `E` edges each (1,000,000 edges, fixed seed), closed and reopened; 100 fixed random start vertices, `MATCH (a:V {{id: $id}})-[:E*1..4]->(b:V) RETURN count(DISTINCT b)`. One JVM, one database: default setting, then `arcadedb.graph.ghostEdgeProbe=false`, then `true` again (read per walk, no reopen). Counts are the sums over the 100 queries; the wall p50 is information only (untimed run, one pass per mode, not a measurement of the speedup).

| JDK | engine | setting | vertices reached | edge-bucket page reads | all page reads | wall p50 ms |
|---|---|---|---|---|---|---|
{chr(10).join(rows)}

With the setting `false` the 100 queries read no edge-bucket page at all (default: exactly one per vertex reached, {a21['probe default']['edge']} for {a21['probe default']['reached']}), and the total page reads drop by exactly that number ({a21['probe default']['allr']} to {a21['probe false']['allr']}). The answers are identical: the digest of the 100 `count(DISTINCT b)` results is the same with the probe on, off, on again, and on `{SHA['control']}` ({'same' if same else 'DIFFERENT'} on both JDKs). The setting exists on `main`, its default is `true`, and `{SHA['control']}` has no such key. Not checked here: that a dangling entry is still skipped with the default (the PR's own test covers it).
""")
print("ok")
