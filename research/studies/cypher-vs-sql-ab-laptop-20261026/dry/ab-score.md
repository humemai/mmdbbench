# ab.py score: SQL vs openCypher through the Python API, per shape and wheel (arcadedb 26.11.1, native and jvm bindings 2f28a328be, engine a3a5d12457)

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
| point | 0.1543 | 0.1309 | 0.1086 | 0.02858 | 0.0294 | 0.02816 |
| hop1 | 0.5164 | 0.1973 | 0.3972 | 0.04309 | 0.03385 | 0.04236 |
| hop2 | 0.5461 | 0.4733 | 0.579 | 0.1136 | 0.09694 | 0.1107 |
| varlen | 0.8702 | 1.16 | 0.9821 | 0.1517 | 0.1404 | 0.1501 |
| shortest | 0.4231 | 0.3775 | 0.614 | 0.07237 | 0.05383 | 0.07306 |
| scan | 16.07 | 9.725 | 14.51 | 4.817 | 5.243 | 4.796 |
| groupby | 31.46 | 20.19 | 38.73 | 7.847 | 8.042 | 7.947 |
| create1 | 0.5476 | 0.6568 | 0.8788 | 0.3388 | 0.37 | 0.3442 |
| upsert | 0.432 | 0.4941 | 0.5234 | 0.2453 | 0.2311 | 0.238 |
| update | 0.2383 | 0.2639 | 0.2743 | 0.1073 | 0.09961 | 0.1095 |
| batch | 4.404 | 5.438 | 4.476 | 1.767 | 2.166 | 1.8 |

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
