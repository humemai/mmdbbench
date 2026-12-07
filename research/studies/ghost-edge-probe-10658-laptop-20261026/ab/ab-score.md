# ab.py score: cost of #10458's ghost-edge probe (A = main, probe on; B = probe off; Z = A again)

ab.py --noise, ABBA, round 0 dropped. Ratio B/A = probe-off over probe-on: < 1 means the probe costs time. COST = A/B = 1/ratio, interval [1/hi, 1/lo]. Values: mean ms per query of a run (>= 200 queries, warm-up discarded).

Runs kept (CHECK ok): 126; runs without CHECK ok ignored: 0.

## probe costs > 10%

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| am | vl2 | Cypher [*1..2] count(DISTINCT b) | 11 | 0.827 | [0.820, 0.833] | [1.200, 1.220] | 0.01325 / 0.0109 | 1.00 | 1.000 [0.992, 1.008] (8) |  |
| am | vl4 | Cypher [*1..4] count(DISTINCT b) (the issue's shape) | 11 | 0.753 | [0.734, 0.766] | [1.305, 1.362] | 0.252 / 0.1887 | 1.00 | 1.030 [1.009, 1.047] (8) |  |
| am | vl6 | Cypher [*1..6] count(DISTINCT b) | 11 | 0.737 | [0.729, 0.745] | [1.342, 1.372] | 6.591 / 4.861 | 1.00 | 1.010 [0.992, 1.020] (8) |  |
| am | vl4typed | Cypher [:R*1..4] count(DISTINCT b) | 11 | 0.876 | [0.855, 0.880] | [1.136, 1.170] | 0.017 / 0.0149 | 1.00 | 1.009 [0.988, 1.015] (8) |  |
| am | vl4where | Cypher [*1..4] WHERE b.kind = 'k1' count(DISTINCT b) | 11 | 0.781 | [0.756, 0.791] | [1.264, 1.323] | 0.3067 / 0.2384 | 1.00 | 1.012 [0.982, 1.057] (8) |  |
| am | vl3rows | Cypher [*1..3] RETURN DISTINCT b.id (rows) | 11 | 0.837 | [0.832, 0.850] | [1.176, 1.202] | 0.0768 / 0.06565 | 90.55 | 1.033 [0.970, 1.068] (8) |  |
| am | vl3limit | Cypher [*1..3] RETURN DISTINCT b.id LIMIT 10 | 11 | 0.769 | [0.760, 0.780] | [1.282, 1.316] | 0.02195 / 0.0169 | 10.00 | 1.002 [0.973, 1.019] (8) |  |
| am | vl2both | Cypher undirected [*1..2] count(DISTINCT b) | 11 | 0.740 | [0.704, 0.777] | [1.287, 1.420] | 0.2527 / 0.1795 | 1.00 | 1.043 [1.005, 1.081] (8) |  |
| am | pathcount3 | Cypher [*1..3] count(b) (paths) | 11 | 0.817 | [0.799, 0.834] | [1.199, 1.252] | 0.05355 / 0.0431 | 1.00 | 1.001 [0.938, 1.061] (8) |  |

## between 3% and 10%

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|

## not measurable

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| am | hop1 | control: fixed 1 hop, returns rows | 11 | 1.026 | [0.975, 1.026] | [0.975, 1.026] | 0.0039 / 0.0039 | 2.29 | 1.026 [0.975, 1.040] (8) |  |
| am | hop2 | control: fixed 2 hops, count(DISTINCT b) | 11 | 1.012 | [0.988, 1.024] | [0.977, 1.012] | 0.00835 / 0.0084 | 1.00 | 1.012 [1.000, 1.025] (8) |  |
| am | shortest | Cypher shortestPath [*..6] | 11 | 0.990 | [0.980, 1.015] | [0.985, 1.020] | 0.06075 / 0.06015 | 0.10 | 0.994 [0.965, 1.039] (8) |  |
| am | sqltraverse | SQL TRAVERSE out() MAXDEPTH (4 am, 2 dn) | 11 | 0.995 | [0.981, 1.033] | [0.968, 1.019] | 0.2394 / 0.2408 | 1.00 | 1.000 [0.992, 1.004] (8) |  |
| am | sqlmatch | SQL MATCH while $depth < (4 am, 2 dn), DISTINCT | 11 | 1.012 | [0.976, 1.058] | [0.945, 1.025] | 0.5056 / 0.5043 | 1.00 | 0.990 [0.955, 1.040] (8) |  |
| am | sqlshort | SQL shortestPath() | 11 | 0.986 | [0.969, 0.994] | [1.006, 1.032] | 0.2052 / 0.2031 | 1.00 | 1.006 [0.982, 1.021] (8) |  |

## WEAK (not classified)

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| dn | hop1 | control: fixed 1 hop, returns rows | 7 | 1.014 | [0.980, 1.027] | [0.974, 1.020] | 0.01475 / 0.01485 | 23.75 | 1.000 [0.987, 1.014] (9) |  |
| dn | hop2 | control: fixed 2 hops, count(DISTINCT b) | 7 | 1.007 | [0.980, 1.013] | [0.987, 1.020] | 0.245 / 0.2454 | 1.00 | 0.982 [0.940, 1.006] (9) |  |
| dn | vl2 | Cypher [*1..2] count(DISTINCT b) | 7 | 0.751 | [0.742, 0.781] | [1.280, 1.348] | 0.6839 / 0.5204 | 1.00 | 0.975 [0.966, 1.009] (9) |  |
| dn | vl4 | Cypher [*1..4] count(DISTINCT b) (the issue's shape) | 7 | 0.910 | [0.906, 0.939] | [1.065, 1.104] | 88.71 / 81.93 | 1.00 | 0.980 [0.965, 1.015] (9) |  |
| dn | vl6 | Cypher [*1..6] count(DISTINCT b) | 7 | 0.925 | [0.916, 0.942] | [1.062, 1.092] | 98.33 / 91.57 | 1.00 | 0.984 [0.971, 1.013] (9) |  |
| dn | vl4typed | Cypher [:R*1..4] count(DISTINCT b) | 7 | 0.807 | [0.798, 0.860] | [1.163, 1.253] | 24.37 / 19.81 | 1.00 | 0.982 [0.958, 1.022] (9) |  |
| dn | vl4where | Cypher [*1..4] WHERE b.kind = 'k1' count(DISTINCT b) | 7 | 0.942 | [0.906, 0.947] | [1.056, 1.104] | 89.76 / 83.5 | 1.00 | 0.978 [0.972, 0.998] (9) |  |
| dn | vl3rows | Cypher [*1..3] RETURN DISTINCT b.id (rows) | 7 | 0.819 | [0.809, 0.825] | [1.212, 1.236] | 26.51 / 21.85 | 26434.31 | 0.993 [0.964, 1.013] (9) |  |
| dn | vl3limit | Cypher [*1..3] RETURN DISTINCT b.id LIMIT 10 | 7 | 0.805 | [0.779, 0.823] | [1.215, 1.284] | 0.0159 / 0.01265 | 10.00 | 1.006 [0.957, 1.013] (9) |  |
| dn | vl2both | Cypher undirected [*1..2] count(DISTINCT b) | 7 | 0.583 | [0.565, 0.593] | [1.686, 1.770] | 3.218 / 1.832 | 1.00 | 1.007 [0.977, 1.016] (9) |  |
| dn | pathcount3 | Cypher [*1..3] count(b) (paths) | 7 | 0.762 | [0.744, 0.797] | [1.255, 1.344] | 27.01 / 20.27 | 1.00 | 1.009 [0.959, 1.042] (9) |  |
| dn | shortest | Cypher shortestPath [*..6] | 7 | 0.994 | [0.992, 1.019] | [0.981, 1.008] | 0.1081 / 0.108 | 1.00 | 0.985 [0.964, 1.032] (9) |  |
| dn | sqltraverse | SQL TRAVERSE out() MAXDEPTH (4 am, 2 dn) | 7 | 1.009 | [0.996, 1.023] | [0.978, 1.004] | 0.6952 / 0.6957 | 1.00 | 0.993 [0.971, 1.009] (9) |  |
| dn | sqlmatch | SQL MATCH while $depth < (4 am, 2 dn), DISTINCT | 7 | 0.972 | [0.963, 0.992] | [1.008, 1.038] | 1.399 / 1.36 | 1.00 | 1.004 [0.961, 1.016] (9) |  |
| dn | sqlshort | SQL shortestPath() | 7 | 0.991 | [0.986, 1.009] | [0.991, 1.014] | 0.0993 / 0.09915 | 1.00 | 0.994 [0.977, 1.021] (9) |  |

## A/A control (Z vs A), per graph

| graph | figures | with >= 10 clean pairs | CI excludes 1.00 | of those outside [0.97, 1.03] | control |
|---|---|---|---|---|---|
| am | 15 | 0 | 2 (vl4, vl2both) | 2 | NOT clean |
| dn | 15 | 0 | 1 (vl4where) | 0 | NOT clean |

## Findings (answers that differ between arms, mismatches against the vertex API, failures; reported, not errors)

- none: every shape returned the same answer digest in every run of a graph, and the REF checks agreed.

**Result: WEAK, not reportable (dn hop1: 7 clean pairs on probe-off vs on (need 10); dn hop2: 7 clean pairs on probe-off vs on (need 10); dn vl2: 7 clean pairs on probe-off vs on (need 10); dn vl4: 7 clean pairs on probe-off vs on (need 10); dn vl6: 7 clean pairs on probe-off vs on (need 10); dn vl4typed: 7 clean pairs on probe-off vs on (need 10); dn vl4where: 7 clean pairs on probe-off vs on (need 10); dn vl3rows: 7 clean pairs on probe-off vs on (need 10); dn vl3limit: 7 clean pairs on probe-off vs on (need 10); dn vl2both: 7 clean pairs on probe-off vs on (need 10); dn pathcount3: 7 clean pairs on probe-off vs on (need 10); dn shortest: 7 clean pairs on probe-off vs on (need 10); dn sqltraverse: 7 clean pairs on probe-off vs on (need 10); dn sqlmatch: 7 clean pairs on probe-off vs on (need 10); dn sqlshort: 7 clean pairs on probe-off vs on (need 10); am A/A control: only 0 of 15 figures have >= 10 clean pairs; dn A/A control: only 0 of 15 figures have >= 10 clean pairs).**
