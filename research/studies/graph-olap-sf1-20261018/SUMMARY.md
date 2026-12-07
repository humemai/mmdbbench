REMOVE WHEN: #10258 (fix for our #10255) is merged and the triangles-with-GAV row is re-measured on its merge (2026-10-19: no new issue needed, the lead is #10255).

# ArcadeDB sf1full graph analytics: why the lane censors (2026-10-18)

Setup: whole LDBC SF1 network (9,892 Person, 180,623 KNOWS, 13.58M message edges), loaded with the lane's DDL/loader (Golap.java, 230 s per build), JDK 25, cpuset 4-7, 5g heap, laptop (ratios only). Main = 5fbf2c0ff8 (26.11.1-SNAPSHOT), r2 = 26.10.2. View = the lane's full-network GAV (READY in 21 s on both). Per call wall limit 120 s. Query texts = graph_common.py verbatim. Raw: out/*.txt, run via all.sh / run.sh.

"Censored" in the lane means fewer than 100 iterations fit in the 300 s budget (l2_graph.py: `len(lat) < OLAP_ITERATIONS`), not that one call ran past it. Any call over ~3 s is censored.

## Timings, first / warm ms (answers identical on both builds, JDK 21 main identical to JDK 25, and equal to every comparator digest in the rows)

| query | answer | GAV r2 | GAV main | no-GAV r2 | no-GAV main |
|---|---|---|---|---|---|
| triangles | 387573 | 6979 / 6714 | 6465 / 6311 | >120 s | >120 s |
| q1 | 179510748 | 356 / 195 | 278 / 159 | 5281 / 2834 | 4706 / 2895 |
| q2 | 943416 | 383 / 188 | 361 / 182 | 4995 / 4376 | 5181 / 4553 |
| q3 | 554754 | 204 / 127 | 193 / 140 | 759 / 528 | 774 / 520 |
| q5 | 12501170 | 321 / 294 | 340 / 289 | 16850 / 16559 | 16910 / 16868 |
| q8 | 6241640 | 193 / 167 | 207 / 171 | 1842 / 1830 | 1868 / 1843 |

JDK 21, main: triangles GAV 7553 / 7254; q5 no-GAV 17934 / 17243; q2 no-GAV 5470 / 4889 (same as JDK 25).

## Hot frames (JFR profile, warm call, main)
- triangles with GAV (627 samples): plan is GAVExpandAll(a-b) > Filter(a.id<b.id) > GAVExpandAll(b-c) > Filter(b.id<c.id) > GAVExpandInto(c-a), 98,920 estimated rows. 99% in GAVExpandInto.fetchMore, 66% under FilterOperator. Self time: HashMap.getNode/putVal 42% (ResultInternal.setProperty 18.5%, getProperty 11%, toPropertyValue 6%), NodeIdMapping.getGlobalId 13%, Arrays.binarySearch 18%, DatabaseContext.getContextIfExists 8%, ColumnStore.getColumn 8%, GAVEdgeRef.sameEndpoints 5%. It builds a ResultInternal property map per intermediate row and filters a.id<b.id after the expansion instead of inside it.
- q5 no-GAV (1785 samples): EXPLAIN shows "COUNT CHAIN PATHS (CSR count-push-down)". 98% in CSRCountStep > PropagateChainOp.expandNeighbors > RidLongHashMap.forEach, self time in Binary.slice 25%, PageManager.getCachedPage 11%, PageId.equals/hashCode 14%, Binary.<init> 8.5%: per-vertex page reads on the OLTP path (the push-down is on, the neighbour fetch is the cost).

## Verdicts (mini p50 = rows file, 26.10.1; ratio = ArcadeDB / best comparator, cross-host-same-mini)
- triangles, GAV: LEAD. 6.4 s on main, no better than 26.10.2 (6.7 s), so #9415 does not show here (I did not check that 5fbf2c0ff8 contains it). Frames above. Mini 16,003 ms vs duckpgq 297 ms (ladybug 318): 54x. Neo4j 14,403, FalkorDB 5,211.
- triangles, no GAV: EXPECTED (control arm). >120 s on both builds, no view; mini 178 s vs 297 ms.
- q1, q2, q3, q5, q8 with GAV: not an issue. 160-290 ms warm on both builds, uncensored on mini.
- q1 no-GAV: EXPECTED (control arm), 2.9 s warm; mini 2957 vs ladybug 199: 15x.
- q2 no-GAV: EXPECTED, 4.4 s; mini 6474 vs duckpgq 117: 55x.
- q3 no-GAV: EXPECTED, 0.5 s here (mini 4569 vs duckpgq 48: 95x; the laptop-to-mini gap is larger than a host factor, not chased).
- q5 no-GAV: EXPECTED for the control arm, 16.9 s; weakest candidate for a lead (push-down active, per-vertex page cost): mini 17944 vs ladybug 287: 62x.
- q8 no-GAV: EXPECTED, 1.8 s; mini 11671 vs ladybug 524: 22x.
- FIXED ON MAIN: none. Main and 26.10.2 differ by under 10% everywhere.

Filing note: only triangles-with-GAV is a published-arm gap; file it as a perf issue with the frames and the 54x mini ratio (needs the 26.10.1-to-main check on #9415 first). Not tested: 26.10.1 jars on the laptop (jars-26101 exists), server arm.

2026-10-19: the triangles-with-GAV lead is our #10255 (triangle count as one MATCH), fixed by lvca's #10258, pre-verified on its heads 570397fa5e and 7118472f35 (gav-triangle-rows: 14 ms against 1759 ms on main at 10,000 vertices). At #10258's merge, rerun Golap.java triangles with GAV on SF1 here as the large-graph check. q5 no-GAV is the control arm, not filed.
