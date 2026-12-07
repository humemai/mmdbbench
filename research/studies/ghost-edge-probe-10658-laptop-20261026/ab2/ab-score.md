# ab.py score: cost of #10458's ghost-edge probe (A = main, probe on; B = probe off; Z = A again)

ab.py --noise, ABBA, round 0 dropped. Ratio B/A = probe-off over probe-on: < 1 means the probe costs time. COST = A/B = 1/ratio, interval [1/hi, 1/lo]. Values: mean ms per query of a run (>= 200 queries, warm-up discarded).

Runs kept (CHECK ok): 126; runs without CHECK ok ignored: 0.

## probe costs > 10%

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| am | vl2 | Cypher [*1..2] count(DISTINCT b) | 10 | 0.823 | [0.813, 0.840] | [1.190, 1.230] | 0.0132 / 0.0109 | 1.00 | 0.992 [0.970, 1.023] (11) |  |
| am | vl4 | Cypher [*1..4] count(DISTINCT b) (the issue's shape) | 10 | 0.739 | [0.722, 0.758] | [1.319, 1.385] | 0.2594 / 0.1891 | 1.00 | 1.002 [0.972, 1.029] (11) |  |
| am | vl6 | Cypher [*1..6] count(DISTINCT b) | 10 | 0.743 | [0.731, 0.750] | [1.333, 1.368] | 6.653 / 4.907 | 1.00 | 0.989 [0.976, 1.028] (11) |  |
| am | vl4typed | Cypher [:R*1..4] count(DISTINCT b) | 10 | 0.881 | [0.871, 0.897] | [1.115, 1.148] | 0.01685 / 0.0149 | 1.00 | 1.012 [0.982, 1.030] (11) |  |
| am | vl4where | Cypher [*1..4] WHERE b.kind = 'k1' count(DISTINCT b) | 10 | 0.763 | [0.752, 0.785] | [1.274, 1.330] | 0.3131 / 0.2449 | 1.00 | 1.015 [0.982, 1.037] (11) |  |
| am | vl3rows | Cypher [*1..3] RETURN DISTINCT b.id (rows) | 10 | 0.860 | [0.827, 0.868] | [1.152, 1.209] | 0.07805 / 0.0657 | 90.55 | 1.000 [0.967, 1.043] (11) |  |
| am | vl3limit | Cypher [*1..3] RETURN DISTINCT b.id LIMIT 10 | 10 | 0.775 | [0.753, 0.779] | [1.284, 1.328] | 0.02185 / 0.0169 | 10.00 | 1.005 [0.977, 1.023] (11) |  |
| am | vl2both | Cypher undirected [*1..2] count(DISTINCT b) | 10 | 0.699 | [0.675, 0.741] | [1.350, 1.481] | 0.249 / 0.1764 | 1.00 | 1.028 [0.930, 1.079] (11) |  |
| am | pathcount3 | Cypher [*1..3] count(b) (paths) | 10 | 0.807 | [0.788, 0.825] | [1.212, 1.269] | 0.053 / 0.04235 | 1.00 | 0.992 [0.965, 1.056] (11) |  |
| dn | vl2 | Cypher [*1..2] count(DISTINCT b) | 10 | 0.764 | [0.753, 0.779] | [1.284, 1.328] | 0.677 / 0.5202 | 1.00 | 1.003 [0.982, 1.021] (12) |  |
| dn | vl4typed | Cypher [:R*1..4] count(DISTINCT b) | 10 | 0.799 | [0.768, 0.834] | [1.199, 1.302] | 24.45 / 19.57 | 1.00 | 0.990 [0.969, 1.009] (12) |  |
| dn | vl3rows | Cypher [*1..3] RETURN DISTINCT b.id (rows) | 10 | 0.827 | [0.817, 0.834] | [1.199, 1.224] | 26.68 / 22 | 26434.31 | 0.994 [0.978, 1.007] (12) |  |
| dn | vl3limit | Cypher [*1..3] RETURN DISTINCT b.id LIMIT 10 | 10 | 0.791 | [0.780, 0.806] | [1.241, 1.282] | 0.016 / 0.0127 | 10.00 | 0.987 [0.966, 1.006] (12) |  |
| dn | vl2both | Cypher undirected [*1..2] count(DISTINCT b) | 10 | 0.568 | [0.562, 0.585] | [1.709, 1.779] | 3.248 / 1.842 | 1.00 | 0.990 [0.974, 1.011] (12) |  |
| dn | pathcount3 | Cypher [*1..3] count(b) (paths) | 10 | 0.753 | [0.727, 0.799] | [1.252, 1.376] | 27.12 / 20.47 | 1.00 | 0.982 [0.963, 1.000] (12) |  |

## between 3% and 10%

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| dn | vl4 | Cypher [*1..4] count(DISTINCT b) (the issue's shape) | 10 | 0.914 | [0.912, 0.926] | [1.080, 1.096] | 88.51 / 81.09 | 1.00 | 1.009 [0.991, 1.025] (12) |  |
| dn | vl6 | Cypher [*1..6] count(DISTINCT b) | 10 | 0.933 | [0.921, 0.937] | [1.067, 1.086] | 98.59 / 90.69 | 1.00 | 1.009 [0.979, 1.025] (12) |  |
| dn | vl4where | Cypher [*1..4] WHERE b.kind = 'k1' count(DISTINCT b) | 10 | 0.938 | [0.916, 0.945] | [1.058, 1.092] | 90.3 / 83.11 | 1.00 | 0.982 [0.967, 1.006] (12) |  |

## not measurable

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| am | hop1 | control: fixed 1 hop, returns rows | 10 | 1.000 | [0.974, 1.026] | [0.975, 1.027] | 0.0039 / 0.0039 | 2.29 | 0.974 [0.949, 1.026] (11) |  |
| am | hop2 | control: fixed 2 hops, count(DISTINCT b) | 10 | 1.006 | [0.982, 1.024] | [0.977, 1.018] | 0.0083 / 0.0084 | 1.00 | 1.000 [0.964, 1.024] (11) |  |
| am | shortest | Cypher shortestPath [*..6] | 10 | 0.993 | [0.971, 1.009] | [0.991, 1.030] | 0.0615 / 0.06025 | 0.10 | 0.998 [0.988, 1.010] (11) |  |
| am | sqltraverse | SQL TRAVERSE out() MAXDEPTH (4 am, 2 dn) | 10 | 0.990 | [0.982, 1.030] | [0.971, 1.018] | 0.244 / 0.2425 | 1.00 | 0.978 [0.973, 1.014] (11) |  |
| am | sqlmatch | SQL MATCH while $depth < (4 am, 2 dn), DISTINCT | 10 | 1.002 | [0.963, 1.037] | [0.964, 1.038] | 0.5092 / 0.5094 | 1.00 | 1.006 [0.981, 1.029] (11) |  |
| am | sqlshort | SQL shortestPath() | 10 | 0.995 | [0.984, 1.015] | [0.985, 1.016] | 0.2082 / 0.205 | 1.00 | 1.009 [0.983, 1.017] (11) |  |
| dn | hop1 | control: fixed 1 hop, returns rows | 10 | 1.010 | [0.980, 1.027] | [0.974, 1.020] | 0.01485 / 0.0149 | 23.75 | 1.000 [0.980, 1.010] (12) |  |
| dn | hop2 | control: fixed 2 hops, count(DISTINCT b) | 10 | 0.996 | [0.984, 1.014] | [0.986, 1.016] | 0.2405 / 0.245 | 1.00 | 0.976 [0.966, 1.003] (12) |  |
| dn | shortest | Cypher shortestPath [*..6] | 10 | 0.996 | [0.983, 1.028] | [0.973, 1.017] | 0.1097 / 0.1094 | 1.00 | 0.994 [0.976, 1.005] (12) |  |
| dn | sqltraverse | SQL TRAVERSE out() MAXDEPTH (4 am, 2 dn) | 10 | 0.985 | [0.978, 0.996] | [1.004, 1.022] | 0.6968 / 0.6932 | 1.00 | 0.988 [0.981, 0.994] (12) |  |
| dn | sqlmatch | SQL MATCH while $depth < (4 am, 2 dn), DISTINCT | 10 | 0.999 | [0.946, 1.006] | [0.994, 1.057] | 1.373 / 1.382 | 1.00 | 0.996 [0.977, 1.028] (12) |  |
| dn | sqlshort | SQL shortestPath() | 10 | 1.006 | [0.984, 1.021] | [0.979, 1.016] | 0.1003 / 0.09965 | 1.00 | 0.992 [0.977, 1.002] (12) |  |

## WEAK (not classified)

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|

## A/A control (Z vs A), per graph

| graph | figures | with >= 10 clean pairs | CI excludes 1.00 | of those outside [0.97, 1.03] | control |
|---|---|---|---|---|---|
| am | 15 | 15 | 0 | 0 | clean |
| dn | 15 | 15 | 1 (sqltraverse) | 0 | clean |

## Findings (answers that differ between arms, mismatches against the vertex API, failures; reported, not errors)

- none: every shape returned the same answer digest in every run of a graph, and the REF checks agreed.

**Result: ok (every figure has >= 10 clean pairs and a CI width <= 0.10, the A/A controls are clean, no collision).**
