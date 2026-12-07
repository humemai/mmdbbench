# perf-3hop-undirected-20261008: where the 62x comes from

Date 2026-10-08. Laptop only, nothing on mini, nothing posted. No upstream issue drafted (no engine or planner defect found).

## Verdict
The 62x is not an engine or planner inefficiency. It is the data. The directed text follows the one stored direction of each friendship (LDBC stores one edge per pair), so it walks a thin, nearly acyclic subset. The undirected text walks every incident edge. The fair cost is the number of 3-edge paths, not 2^3.

- Paths the pattern enumerates over the 30 start ids (`RETURN count(*)`, no filter, no distinct): directed 415,943, undirected 12,275,889, so 29.5x. With the age filter: 207,366 vs 6,172,090, 29.8x. Over all 9,892 persons: mean paths 20,030 directed vs 462,600 undirected (23x); median per-start ratio 40x (python walk counts, `prog/` not needed).
- Time per path is LOWER undirected. Official 26.10.1, no view, h3 paths only: 0.55 us/path directed, 0.41 us/path undirected. Filtered text: 0.86 vs 0.74 us/path. Main with view: 0.17 vs 0.14.
- Total time ratio over the 30 ids (sum of per-id best of 3): 25x (official, no view) and 23x (main, view). The headline 62x is a ratio of per-id MEDIANS: directed has 5 of 30 starts with zero paths and a long cheap tail, undirected has 1, so the median directed read (4.5 ms) sits far below its mean (11.9 ms) while the undirected median (342 ms) sits near its mean (302 ms). Per-id time ratio median 57x, ratio of sums 25x. Same query, same data, same engine: 62x median-of-medians = about 25x to 30x of work plus the skew of the directed distribution.
- Hop by hop (official, no view, median ms per read): 1-hop 0.18 dir / 0.07 und, 2-hop 0.85 / 3.4, 3-hop filtered 4.5 / 342. 2-hop undirected costs 4x, as expected from 6x paths.

## Plans (EXPLAIN, `out/plan-*.txt`)
Directed and undirected are the same plan shape with identical cost estimates (24,485.9, 4,500 rows): `NodeIndexSeek(p)`, `ExpandAll` x3, `Filter x.age > 41` last, then `AGGREGATION count(DISTINCT x)`. The planner estimates the same cardinality for `->` and `-`, so it does not model the 30x difference, but there is only one possible order (anchor on the unique id index), so this changes no decision. The filter is on the far-end vertex and cannot be pushed earlier. With a Graph Analytical View the plan is one `GAVFusedChain(provider=gav, hops=3, unique relationships)` for both texts, at both SHAs; the view IS used by the undirected form.

Costs inside the plan, undirected, official, no view (sum over 30 ids, ms): expansion only (`count(*)`, 12.3M paths) 5,069; plus x.age filter, count(*) 8,000; plus `count(DISTINCT x)` 9,052. The filter loads x.age for each of 12.3M path ends, but only 127,802 distinct x qualify in total; a distinct-before-filter step for `count(DISTINCT x)` would cut this by up to 2x. That is an optimization opportunity, not a 62x cause, and no repro was built for it.

## Rewrite of the same semantics
Eight directed patterns UNIONed (distinct x, same answers, 127,802 summed): 1.2x to 1.3x SLOWER than the single undirected pattern (main, no view: 446 vs 387 ms median; official 453 vs 342; with view 140 vs 66). So there is no planner win from splitting the directions. The lane's text is not changed.

## Graph Analytical View
Undirected filtered, main, JDK 25: view is 4x faster (ab.py below). Official 26.10.1 with view: median 63.9 ms vs 341.8 ms without. Directed with view: official 1.5 ms vs 4.5 ms. The directed:undirected ratio with a view is still 21x (mean) to 65x (median), same cause. The view arm is the best arm for this read.

## Answers
Identical across directed/undirected prefixes where they should be, across both builds and view on/off, and across union8: undirected filtered sum 127,802, directed filtered sum 27,175 (also equal to the pindiff run). 1-hop sums 385 dir / 839 und; 2-hop 14,548 / 86,595. Raw per-id rows: `out/survey-*.txt`.

## ab.py verdicts (cores 12-15, docker, -m 4g, -Xmx2g, JDK 25 with compact headers, 14 rounds, `--noise ~/build-scratch/laptop_noise.jsonl`; value = ms for 60 reads of the 30 ids; B/A, >1 = B worse). Files `out/ab-*.jsonl` and `.verdict.txt`.
| A vs B | clean pairs | median ratio and 95% interval | VERDICT |
|---|---|---|---|
| official: directed A, undirected B (no view) | 11 | 20.32 [19.69, 20.97] | B worse by 1869 to 1997 percent |
| main, no view A, view B (undirected) | 10 | 0.254 [0.243, 0.266] | B better by 73 to 76 percent |
| undirected, official 26.10.1 A, main af4ce03048 B (no view) | 9 | 1.014 [0.983, 1.057] | no detectable difference |
| undirected A, 8 directed patterns UNION B (main, no view) | 3 | n/a | too few clean pairs (10 of 13 dropped by temperature or noise). Unverdicted; the first 9-round run (all pairs, no filter) gave B/A about 1.32 and the survey 1.2x to 1.3x |

(The 20x here is the sum-of-30-ids ratio, matching the 25x survey ratio within noise; the 62x is the median-of-per-id-medians statistic.)

## JDK 21 (descriptive, one run each, no ab.py; no compact headers flag): directed vs undirected sum over 30 ids, ms
official 426 / 10,316 (24x); main 479 / 9,188 (19x). Same picture as JDK 25.

## Provenance
- Official: `~/build-scratch/repin-official-26101/lib-official`, d36b4ca3ae4c170abc73598e0dffa2bb58e06621 (26.10.1). Main: CI jars of af4ce03048c4a352fd5e6b7de24f8e8075883bd0 (`~/build-scratch/validity-graph-20261008/lib-main`, BUILD-INFO confirms).
- Data: LDBC SF1 persons 9,892, KNOWS 180,623 (CSV direction as stored), same loader and 30 ids (Random(42)) as the pindiff run. Embedded Java, openCypher, `$id` bound.
- Driver `prog/Hop3.java` (survey, plan, time modes), `prog/run.sh`, `prog/abrun.py`, `prog/ab_all.sh`, `prog/summ.py`, `prog/perpath.py`. `out/first9/` holds the first 9-round pass (too many dropped pairs, kept).
- Not done: the lane's SF10 (40x) and the Python-bindings path; SQL forms (the lane's SQL/PGQ arm is DuckPGQ, not ArcadeDB; ArcadeDB SQL MATCH/TRAVERSE not run); lane Python harness; SIMD module flag for the view (`--add-modules jdk.incubator.vector` absent, scalar fallback).
- Caveat on how the pair counts were filtered: temperature differences over 5 C or throttle-count differences between arms drop pairs; the laptop was warm.
