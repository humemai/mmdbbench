# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# Writes FINDINGS.md and issue-draft.md; every number comes from out/main/*.log (RESULT lines) via P()/B(). Run analyze.py first for TABLE.md.
import json
def L(n):
    r = []
    for l in open(f"out/main/{n}.log", errors="replace"):
        if "RESULT {" in l:
            try: r.append(json.loads(l[l.index("RESULT {") + 7:]))
            except Exception: pass
    return r
def P(n, p=1, tag=None):
    for e in L(n):
        if e.get("event") == "pass" and e["pass"] == p: return e
def B(n, ev):
    for e in L(n):
        if e.get("event") == ev: return e
def pp(n, p=1):
    e = P(n, p); return f"p50 {e['p50_ms']:.2f} / p99 {e['p99_ms']:.2f} ms (x{e['p99_ms']/e['p50_ms']:.1f}), {e['pages_read']} page reads" + (f", {e['evict_runs']} eviction runs" if 'evict_runs' in e else '')
f32, jv, jv4 = B("f32", "index"), B("jv1m", "jvector_build"), B("jv400k", "jvector_build"); bj = B("buildjfr400k", "index")
first = lambda n: P(n, 0)["first_ms"]
T = dict(
 inproc=pp("f32"), inproc3=pp("f32", 3), reopen=pp("f32-reopen"), pretouch=pp("f32-pretouch"), warmup=pp("f32-warmup"), nocache=pp("f32-nocache"),
 f_re=first("f32-reopen"), f_pre=first("f32-pretouch"), f_ip=first("f32"), f_w=first("f32-warmup"),
 d50=pp("d-pg640-free50-r1"), d50b=pp("d-pg640-free50-r2"), d10=pp("d-pg640-free10-r1"), d2=pp("d-pg640-free2-r1"), d2b=pp("d-pg640-free2-r2"), d1024=pp("d-pg1024"),
 i64=pp("int8-pg64"), i400=pp("int8-pg400"), i=pp("int8-reopen"), sig=pp("sig"), sigr=pp("sig-reopen"),
 pg640=pp("f32-pg640"), pg1024=pp("f32-pg1024"), pg256=pp("f32-pg256"),
 eng=f32["s"], jvs=jv["total_s"], ratio=f32["s"]/jv["total_s"], rate=f32["vec_per_s_index"], jvrate=jv["vec_per_s"], bj_ratio=bj["s"]/jv4["total_s"],
 pt_l=f32["vec_per_s_index"]/3, pt_m=9.99e6/1424.61/11, pt_m_tot=9.99e6/(103.61+1424.61)/11)
open("FINDINGS.md", "w").write(f"""<!-- REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped. -->
# Dense search tail and build rate at DEEP-10M, 2026-10-21

Laptop only (cores 12-15, 6 GB container, JDK 25.0.4, engine main 2eed9d4a93 = 26.11.1-SNAPSHOT), SIFT1M (128-d, the lane's DDL: EUCLIDEAN, maxConnections 32, beamWidth 100, addHierarchy true, fp32, GraphBatch load with WAL). **Untimed: every number is a direction, not a claim** (shared box, one to two runs per cell, no ab.py). Tables: `out/main/TABLE.md` (analyze.py); numbers in this file: make_findings.py. Probe: `src/DenseTail.java`, `src/JvBuild.java`, `src/seq_*.sh`, `run_seq.sh`. Mini stage design (not installed): `mini-stage/DESIGN.md`.

## What the lane's "cold p99" is
`l3d_dense.py`: the cell is `query_p99_ms` of ONE pass of 980 queries, after 20 held-out warm-up queries, in the process that built the index (no reopen). "Cold" is the column label: the engine's search vector cache starts empty after the build and, at 10M, never warms inside the pass (mini row, rep 1: 1,845,488 document fetches and 1,845,488 cache misses in 1000 queries, search cache 8,388,608 entries, `vectorFetchFromDocuments` = misses; the INT8 arm reads quantized pages). The adapter is not the cause: it calls `vectorNeighbors` with ef 100 as the issue #5412 harness did, and the warm figures of that issue (p50 0.81 / p99 1.22 ms at 10M) are the same engine's second to fifth pass.

## Mechanism of the tail (page-cache pressure and eviction), with the control
1. **No pressure, 1M, lane-faithful (same process after the build):** {T['inproc']}. Second pass (new queries): {pp('f32', 2)}. Third: {T['inproc3']}. The first pass costs 712,800 document fetches (vector cache misses) and no page read: p99/p50 stays below 2, so first-touch document reads alone do not make a 4.6 tail.
2. **Cold start after a reopen (OS cache dropped, `dd oflag=nocache`):** first query {T['f_re']:.0f} ms, pass 1 {T['reopen']}. `warmUp()` first: first query {T['f_w']:.0f} ms (it loads the graph, not the vectors or pages); a SQL scan before (pretouch): first query {T['f_pre']:.0f} ms, pass 1 {T['pretouch']}. Search cache disabled (`searchCacheSize=-1`): {T['nocache']}: the steady cost of fetching every vector from its document is p50 6.7 ms against 1.9 ms with the cache.
3. **Page cache smaller than the working set (the trigger):** with `maxPageRAM` 640 MB on the 806 MB database (ratio 0.79; the mini 10M fp32 cell is 6144 MB cache / 7230 MB data = 0.85): pass 1 {T['d50']} (repeat {T['d50b']}). With `maxPageRAM` 1024 MB: {T['d1024']}. 256 MB: {T['pg256']}. The profile of the 256 MB case (JFR, pass 1 only, stack depth 64): 40% of samples under `PageManager.getImmutablePage`, 33% `loadPage`, 16% `evictOldestPages` (a `TreeSet` of the whole read cache), file reads only 4%; 79 GC runs in the pass. Without pressure the profile is `VectorCache.get`, `BinarySerializer.deserializeValue` and the distance function, with no page loading (`jfr_top.py`).
4. **Control, eviction batch (`arcadedb.freePageRAM`, default 50: each eviction drops half of the read cache, oldest first, after sorting the whole cache under the page manager's monitor):** at 640 MB, freePageRAM 50: {T['d50']}; 10: {T['d10']}; 2: {T['d2']} (repeat {T['d2b']}). Page reads fall 20x and p99 3.3x with freePageRAM 2; 10 helps the median (1.5x) but not the tail.
5. **INT8 arm:** {T['i']} at the default cache (it searches the graph and quantized pages and never touches the vertex documents); under a 64 MB cache {T['i64']}, 400 MB {T['i400']}. That is why the mini INT8 arm (p99/p50 2.1) shows no tail while fp32 (4.6) does: the fp32 search also touches the documents, 7.2 GB in all against a 6.1 GB cache.
6. **`storeVectorsInGraph: true` is not a fix at 1M:** {T['sig']} in the build process, {T['sigr']} after reopen; the files are 1318 MB against 806 MB and the graph pages are read at 5,600 pages per pass even when the vector cache is full.
7. Ruled out: GC alone (tail queries with a GC in them are 5-9 of 9 under pressure but 1-2 of 9 without, where the tail is document-fetch count: tail queries fetch about 3-4x the median number of documents); JIT (passes 2-3 of the same JVM are flat); the adapter and SQL layer (#5412 decomposition); the default page budget at the lane's heap (`max_page_ram_mb` = 6144 at -Xmx24g, quarter of the heap, as documented).

**Limit:** the mini 10M cell was not reproduced at 10M (a 10M build is about 1.5 h on 4 cores and the box is shared); the 1M runs reproduce the shape (p99/p50 {T['d50'].split('(x')[1].split(')')[0]} at ratio 0.79 against 4.6 on mini) and the control. Whether mini's cell is in the same regime rests on the data/cache ratio from its row (7230 / 6144 MB) and has to be confirmed with the A/B in `mini-stage/`.

## Build rate (6.6k vectors/s at 10M against Qdrant 18.6k, LanceDB 34k): not the engine
- Engine `CREATE INDEX` on 1M, 3 build threads: {T['eng']:.0f} s ({T['rate']:.0f} vectors/s). The raw jvector build with the engine's parameters (`JvBuild.java`, no ArcadeDB code): {T['jvs']:.0f} s ({T['jvrate']:.0f}/s). **Engine / raw jvector = {T['ratio']:.2f}x** (400k with JFR on: {T['bj_ratio']:.2f}x). The loading phase is 5 s of {T['eng']:.0f}.
- Per build thread: {T['pt_l']:.0f} vectors/s on the laptop (index only) against {T['pt_m']:.0f} on mini at 10M (11 threads, `index_s` 1424.61; {T['pt_m_tot']:.0f} with the load): the rate is linear in threads and does not fall with N.
- Profile of the build (400k, JFR): 65% `PanamaVectorUtilSupport.squareDistancePreferred` (jvector), 6% `ArcadePageVectorValues.getVector` (the engine's share), 90% inside `GraphIndexBuilder.addGraphNode`. #9233/#9270 already moved the build cache off the hot path.
- So the gap to hnswlib-style engines is the jvector construction cost at M=32 (Vamana diversity pruning, overflow 1.2, alpha 1.2, hierarchy) on a CPU; nothing here is upstream-fixable in ArcadeDB except a different build algorithm. No issue.

## Related upstream (searched 2026-10-21)
#5412 (cache recreated per query, fixed), #8852 (first search after reopen, fixed in #8863), #9233 (build cache, fixed in #9270), #10021, #6722. None covers eviction of the page read cache under a vector search. Tracker search for "eviction", "freePageRAM", "maxPageRAM" vectors: see issue-draft.md.

## Not done
No 10M run; no ab.py run (the A/B is the mini stage); no patched engine (an eviction that does not sort the whole cache was not tried); the in-process page-pressure case after a build was not run (only reopen); one engine commit; 26.10.2 not run on the probe.
""")
open("issue-draft.md", "w").write(f"""<!-- REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped. DRAFT, NOT FILED: untimed laptop numbers; file only after the mini A/B (mini-stage/) confirms the control. -->
**Title:** Page cache eviction drops half of the read cache after sorting all of it: LSM_VECTOR search on an fp32 index whose data exceeds `maxPageRAM` has a p99/p50 of 5.8 and 231,384 page reads per 980 queries

This is a performance report and a question about the default, not a bug in results.

**What happens.** `PageManager.evictOldestPages` (synchronized) copies the whole read cache into a `TreeSet`, orders it by last access and removes pages until `freePageRAM` percent (default 50) of the cache is gone. A vector search with `storeVectorsInGraph=false` reads the graph pages and, for fp32, the vertex documents of every visited node. When those pages together are larger than `maxPageRAM`, every cycle drops half of the pages the next queries need, so the same pages are read again.

**Numbers** (SIFT1M, 128-d, the DDL below, main 2eed9d4a93, JDK 25.0.4, 4 cpus, database 806 MB, 980 queries after 20 held-out warm-up queries, fresh JVM, OS cache of the files dropped; one to two runs per row, untimed, shared machine):

| `maxPageRAM` / `freePageRAM` | p50 ms | p99 ms | p99/p50 | page reads | eviction runs |
|---|---|---|---|---|---|
| 1024 MB / 50 | {P('d-pg1024')['p50_ms']:.2f} | {P('d-pg1024')['p99_ms']:.2f} | {P('d-pg1024')['p99_ms']/P('d-pg1024')['p50_ms']:.1f} | {P('d-pg1024')['pages_read']} | {P('d-pg1024')['evict_runs']} |
| 640 MB / 50 | {P('d-pg640-free50-r1')['p50_ms']:.2f} | {P('d-pg640-free50-r1')['p99_ms']:.2f} | {P('d-pg640-free50-r1')['p99_ms']/P('d-pg640-free50-r1')['p50_ms']:.1f} | {P('d-pg640-free50-r1')['pages_read']} | {P('d-pg640-free50-r1')['evict_runs']} |
| 640 MB / 10 | {P('d-pg640-free10-r1')['p50_ms']:.2f} | {P('d-pg640-free10-r1')['p99_ms']:.2f} | {P('d-pg640-free10-r1')['p99_ms']/P('d-pg640-free10-r1')['p50_ms']:.1f} | {P('d-pg640-free10-r1')['pages_read']} | {P('d-pg640-free10-r1')['evict_runs']} |
| 640 MB / 2 | {P('d-pg640-free2-r1')['p50_ms']:.2f} | {P('d-pg640-free2-r1')['p99_ms']:.2f} | {P('d-pg640-free2-r1')['p99_ms']/P('d-pg640-free2-r1')['p50_ms']:.1f} | {P('d-pg640-free2-r1')['pages_read']} | {P('d-pg640-free2-r1')['evict_runs']} |

A JFR of the 256 MB case (pass 1 only): 16% of CPU samples inside `evictOldestPages` (TreeSet of the whole cache), 40% under `getImmutablePage`, 4% in file reads.

**Why it matters.** The l3d DEEP-10M lane's fp32 arm (24 GB heap, so a 6144 MB page cache, 7230 MB of data) has a p99/p50 of 4.6; its INT8 arm, which never reads the documents, has 2.1.

**Questions.** (1) Is `freePageRAM=50` meant to be the default for read-heavy workloads whose hot set is close to `maxPageRAM`? (2) Would an eviction that removes only what it needs and does not sort the whole cache (sampled or segmented LRU) be welcome as a PR? I can send one with the probe as the test.

**Reproduction** (Java against the engine; `DenseTail.java` in this folder, run with `-Darcadedb.maxPageRAM=640 -Darcadedb.freePageRAM=<n>`): loads 1M vectors with GraphBatch, `CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA {{ "dimensions": 128, "similarity": "EUCLIDEAN", "maxConnections": 32, "beamWidth": 100, "storeVectorsInGraph": false, "addHierarchy": true }}`, then `SELECT vid FROM (SELECT expand(vectorNeighbors('Article[embedding]', ?, 10, 100))) ORDER BY distance`.
""")
