# ab.py score: SQL vs openCypher through the Python API, per shape and wheel (arcadedb 26.11.1.dev0, native and jvm 4d012f3114/e353330c5c)

JVM max heap in every kept JVM run: [3072] MiB (bindings default 50% of RAM); native: explicit 50% of MemTotal (env.sh). Graph 100k vertices / mean out-degree 5, 1M documents; arms: A = SQL, B = openCypher, Z = SQL again (A/A).

ab.py --noise, ABBA, round 0 dropped. **Ratio = Cypher / SQL of the mean ms per query; < 1 means Cypher is faster, > 1 means SQL is faster.** All shapes gate. A/A = Z vs A. The two wheels are scored separately.

## jvm wheel

| shape | clean pairs | Cypher / SQL | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status | p50 ratio (reported) |
|---|---|---|---|---|---|---|---|---|
| point | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| hop1 | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| hop2 | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| varlen | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| shortest | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| scan | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| groupby | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| create1 | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| upsert | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| update | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| batch | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |

## native wheel

| shape | clean pairs | Cypher / SQL | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status | p50 ratio (reported) |
|---|---|---|---|---|---|---|---|---|
| point | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| hop1 | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| hop2 | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| varlen | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| shortest | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| scan | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| groupby | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| create1 | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| upsert | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| update | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |
| batch | 1 | - | - | too few clean pairs | 1 | - | WEAK | - |

## Mean ms per query by arm (median over rounds >= 1, runs with CHECK ok)

| shape | jvm SQL (A) | jvm Cypher (B) | jvm SQL again (Z) | native SQL (A) | native Cypher (B) | native SQL again (Z) |
|---|---|---|---|---|---|---|
| point | 0.1674 | 0.1117 | 0.136 | 0.0344 | 0.03533 | 0.03503 |
| hop1 | 0.6238 | 0.232 | 0.4328 | 0.05654 | 0.0433 | 0.05746 |
| hop2 | 0.579 | 0.4342 | 0.4608 | 0.1448 | 0.1499 | 0.1503 |
| varlen | 1.371 | 0.8458 | 1.341 | 0.1979 | 0.1746 | 0.2051 |
| shortest | 0.5377 | 0.3937 | 0.6932 | 0.0809 | 0.06592 | 0.08779 |
| scan | 17.48 | 6.893 | 14.48 | 6.893 | 11.68 | 6.867 |
| groupby | 24.16 | 13.66 | 28.02 | 11.36 | 15.98 | 11.49 |
| create1 | 0.6016 | 0.9106 | 0.8411 | 0.3734 | 0.4146 | 0.3855 |
| upsert | 0.5011 | 0.3847 | 0.6162 | 0.2462 | 0.2534 | 0.2476 |
| update | 0.2545 | 0.1788 | 0.2589 | 0.1208 | 0.114 | 0.1314 |
| batch | 6.925 | 5.446 | 26.63 | 1.76 | 2.326 | 1.678 |

## Language recommendation per shape (generated from the rows above; only status ok counts, WEAK rows are not reportable)

| shape | jvm wheel | native wheel | outlier (Cypher / SQL CI lower end >= 1.50) |
|---|---|---|---|
| point: point lookup by indexed key | not reportable (WEAK) | not reportable (WEAK) | - |
| hop1: 1-hop neighbours | not reportable (WEAK) | not reportable (WEAK) | - |
| hop2: 2-hop neighbours (distinct) | not reportable (WEAK) | not reportable (WEAK) | - |
| varlen: variable-length [*1..3] count | not reportable (WEAK) | not reportable (WEAK) | - |
| shortest: shortest path (3-4 hops) | not reportable (WEAK) | not reportable (WEAK) | - |
| scan: filter + ORDER BY + LIMIT 10 (1M docs) | not reportable (WEAK) | not reportable (WEAK) | - |
| groupby: GROUP BY over 1M docs | not reportable (WEAK) | not reportable (WEAK) | - |
| create1: single-vertex create | not reportable (WEAK) | not reportable (WEAK) | - |
| upsert: upsert (UPDATE..UPSERT vs MERGE) | not reportable (WEAK) | not reportable (WEAK) | - |
| update: small update | not reportable (WEAK) | not reportable (WEAK) | - |
| batch: batched create from a parameter list | not reportable (WEAK) | not reportable (WEAK) | - |

Outliers worth an upstream perf issue (ArcadeDB engine perf has priority): none by the rule.

## Findings (result mismatches and statement errors; also in findings.txt)

- none

**Result: WEAK, not reportable (jvm point: 1 clean pairs, A/A 1 clean pairs; jvm hop1: 1 clean pairs, A/A 1 clean pairs; jvm hop2: 1 clean pairs, A/A 1 clean pairs; jvm varlen: 1 clean pairs, A/A 1 clean pairs; jvm shortest: 1 clean pairs, A/A 1 clean pairs; jvm scan: 1 clean pairs, A/A 1 clean pairs; jvm groupby: 1 clean pairs, A/A 1 clean pairs; jvm create1: 1 clean pairs, A/A 1 clean pairs; jvm upsert: 1 clean pairs, A/A 1 clean pairs; jvm update: 1 clean pairs, A/A 1 clean pairs; jvm batch: 1 clean pairs, A/A 1 clean pairs; native point: 1 clean pairs, A/A 1 clean pairs; native hop1: 1 clean pairs, A/A 1 clean pairs; native hop2: 1 clean pairs, A/A 1 clean pairs; native varlen: 1 clean pairs, A/A 1 clean pairs; native shortest: 1 clean pairs, A/A 1 clean pairs; native scan: 1 clean pairs, A/A 1 clean pairs; native groupby: 1 clean pairs, A/A 1 clean pairs; native create1: 1 clean pairs, A/A 1 clean pairs; native upsert: 1 clean pairs, A/A 1 clean pairs; native update: 1 clean pairs, A/A 1 clean pairs; native batch: 1 clean pairs, A/A 1 clean pairs).**
