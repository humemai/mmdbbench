# ab.py score: SQL vs openCypher through the Python API, per shape and wheel (arcadedb 26.11.1.dev0, e60a748617)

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
| point | 0.1954 | 0.1654 | 0.2314 | 0.05285 | 0.05167 | 0.05223 |
| hop1 | 0.8196 | 0.3353 | 1.539 | 0.1101 | 0.1081 | 0.1116 |
| hop2 | 0.7538 | 0.7701 | 1.318 | 0.2556 | 0.2064 | 0.2555 |
| varlen | 1.934 | 0.8858 | 3.534 | 0.3541 | 0.4738 | 0.3572 |
| shortest | 0.9267 | 0.2361 | 0.7872 | 0.1721 | 0.1306 | 0.1658 |
| scan | 47.17 | 12.74 | 12.85 | 10.18 | 9.764 | 10.28 |
| groupby | 66.64 | 16.74 | 44.34 | 17.85 | 16.91 | 18.46 |
| create1 | 1.199 | 0.7761 | 1.051 | 0.6887 | 0.7112 | 0.6951 |
| upsert | 1.36 | 0.5895 | 0.6037 | 0.4997 | 0.4957 | 0.4902 |
| update | 0.483 | 0.1565 | 0.3744 | 0.2857 | 0.2622 | 0.2875 |
| batch | 7.37 | 4.835 | 5.229 | 3.76 | 4.365 | 3.753 |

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
