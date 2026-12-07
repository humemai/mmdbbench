# ab.py score: SQL vs openCypher through the Python API, per shape and wheel (arcadedb 26.11.1.dev0, native 322be0741e, jvm 4d012f3114/e353330c5c)

JVM max heap in every kept JVM run: [3072] MiB (bindings default 50% of RAM); native: explicit 50% of MemTotal (env.sh). Graph 100k vertices / mean out-degree 5, 1M documents; arms: A = SQL, B = openCypher, Z = SQL again (A/A).

ab.py --noise, ABBA, round 0 dropped. **Ratio = Cypher / SQL of the mean ms per query; < 1 means Cypher is faster, > 1 means SQL is faster.** All shapes gate. A/A = Z vs A. The two wheels are scored separately.

## jvm wheel

| shape | clean pairs | Cypher / SQL | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status | p50 ratio (reported) |
|---|---|---|---|---|---|---|---|---|
| point | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| hop1 | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| hop2 | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| varlen | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| shortest | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| scan | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| groupby | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| create1 | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| upsert | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| update | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| batch | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |

## native wheel

| shape | clean pairs | Cypher / SQL | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status | p50 ratio (reported) |
|---|---|---|---|---|---|---|---|---|
| point | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| hop1 | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| hop2 | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| varlen | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| shortest | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| scan | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| groupby | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| create1 | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| upsert | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| update | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |
| batch | 0 | - | - | too few clean pairs | 0 | - | WEAK | - |

## Mean ms per query by arm (median over rounds >= 1, runs with CHECK ok)

| shape | jvm SQL (A) | jvm Cypher (B) | jvm SQL again (Z) | native SQL (A) | native Cypher (B) | native SQL again (Z) |
|---|---|---|---|---|---|---|
| point | 0.1182 | 0.08276 | 0.1135 | 0.02397 | 0.02352 | 0.02417 |
| hop1 | 0.2155 | 0.243 | 0.2262 | 0.04948 | 0.05381 | 0.04988 |
| hop2 | 0.4051 | 0.3263 | 0.3825 | 0.1197 | 0.09808 | 0.1175 |
| varlen | 0.924 | 0.5393 | 0.9318 | 0.1737 | 0.2706 | 0.1722 |
| shortest | 0.5855 | 0.2447 | 0.3937 | 0.07464 | 0.0611 | 0.07385 |
| scan | 18.26 | 15.35 | 11.54 | 6.359 | 6.491 | 6.353 |
| groupby | 28.08 | 8.459 | 23.47 | 10.52 | 10.37 | 10.48 |
| create1 | 0.5647 | 0.4572 | 0.5928 | 0.2943 | 0.3087 | 0.308 |
| upsert | 0.2537 | 0.427 | 0.4057 | 0.1906 | 0.195 | 0.1875 |
| update | 0.2125 | 0.2001 | 0.2345 | 0.09553 | 0.09235 | 0.09441 |
| batch | 4.274 | 4.283 | 4.632 | 2.09 | 2.35 | 2.113 |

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

**Result: WEAK, not reportable (jvm point: 0 clean pairs, A/A 0 clean pairs; jvm hop1: 0 clean pairs, A/A 0 clean pairs; jvm hop2: 0 clean pairs, A/A 0 clean pairs; jvm varlen: 0 clean pairs, A/A 0 clean pairs; jvm shortest: 0 clean pairs, A/A 0 clean pairs; jvm scan: 0 clean pairs, A/A 0 clean pairs; jvm groupby: 0 clean pairs, A/A 0 clean pairs; jvm create1: 0 clean pairs, A/A 0 clean pairs; jvm upsert: 0 clean pairs, A/A 0 clean pairs; jvm update: 0 clean pairs, A/A 0 clean pairs; jvm batch: 0 clean pairs, A/A 0 clean pairs; native point: 0 clean pairs, A/A 0 clean pairs; native hop1: 0 clean pairs, A/A 0 clean pairs; native hop2: 0 clean pairs, A/A 0 clean pairs; native varlen: 0 clean pairs, A/A 0 clean pairs; native shortest: 0 clean pairs, A/A 0 clean pairs; native scan: 0 clean pairs, A/A 0 clean pairs; native groupby: 0 clean pairs, A/A 0 clean pairs; native create1: 0 clean pairs, A/A 0 clean pairs; native upsert: 0 clean pairs, A/A 0 clean pairs; native update: 0 clean pairs, A/A 0 clean pairs; native batch: 0 clean pairs, A/A 0 clean pairs).**
