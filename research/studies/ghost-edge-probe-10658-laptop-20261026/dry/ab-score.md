# ab.py score: cost of #10458's ghost-edge probe (A = main, probe on; B = probe off; Z = A again)

ab.py --noise, ABBA, round 0 dropped. Ratio B/A = probe-off over probe-on: < 1 means the probe costs time. COST = A/B = 1/ratio, interval [1/hi, 1/lo]. Values: mean ms per query of a run (>= 200 queries, warm-up discarded).

Runs kept (CHECK ok): 12; runs without CHECK ok ignored: 0.

## probe costs > 10%

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|

## between 3% and 10%

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|

## not measurable

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|

## WEAK (not classified)

| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| am | hop1 | control: fixed 1 hop, returns rows | 0 | - | - | - | 0.0248 / 0.0201 | 2.17 | - |  |
| am | hop2 | control: fixed 2 hops, count(DISTINCT b) | 0 | - | - | - | 0.0229 / 0.031 | 1.00 | - |  |
| am | vl2 | Cypher [*1..2] count(DISTINCT b) | 0 | - | - | - | 0.0261 / 0.0312 | 1.00 | - |  |
| am | vl4 | Cypher [*1..4] count(DISTINCT b) (the issue's shape) | 0 | - | - | - | 0.4193 / 0.3024 | 1.00 | - |  |
| am | vl6 | Cypher [*1..6] count(DISTINCT b) | 0 | - | - | - | 5.064 / 3.794 | 1.00 | - |  |
| am | vl4typed | Cypher [:R*1..4] count(DISTINCT b) | 0 | - | - | - | 0.0241 / 0.0403 | 1.00 | - |  |
| am | vl4where | Cypher [*1..4] WHERE b.kind = 'k1' count(DISTINCT b) | 0 | - | - | - | 0.6783 / 1.292 | 1.00 | - |  |
| am | vl3rows | Cypher [*1..3] RETURN DISTINCT b.id (rows) | 0 | - | - | - | 0.1456 / 0.1468 | 132.27 | - |  |
| am | vl3limit | Cypher [*1..3] RETURN DISTINCT b.id LIMIT 10 | 0 | - | - | - | 0.0269 / 0.0184 | 9.83 | - |  |
| am | vl2both | Cypher undirected [*1..2] count(DISTINCT b) | 0 | - | - | - | 0.3948 / 0.2741 | 1.00 | - |  |
| am | pathcount3 | Cypher [*1..3] count(b) (paths) | 0 | - | - | - | 0.118 / 0.0837 | 1.00 | - |  |
| am | shortest | Cypher shortestPath [*..6] | 0 | - | - | - | 0.0958 / 0.0891 | 0.29 | - |  |
| am | sqltraverse | SQL TRAVERSE out() MAXDEPTH (4 am, 2 dn) | 0 | - | - | - | 1.376 / 0.5583 | 1.00 | - |  |
| am | sqlmatch | SQL MATCH while $depth < (4 am, 2 dn), DISTINCT | 0 | - | - | - | 2.884 / 2.005 | 1.00 | - |  |
| am | sqlshort | SQL shortestPath() | 0 | - | - | - | 0.1441 / 0.1199 | 1.00 | - |  |
| dn | hop1 | control: fixed 1 hop, returns rows | 0 | - | - | - | 0.039 / 0.0486 | 23.94 | - |  |
| dn | hop2 | control: fixed 2 hops, count(DISTINCT b) | 0 | - | - | - | 0.3515 / 0.3588 | 1.00 | - |  |
| dn | vl2 | Cypher [*1..2] count(DISTINCT b) | 0 | - | - | - | 0.7156 / 0.6694 | 1.00 | - |  |
| dn | vl4 | Cypher [*1..4] count(DISTINCT b) (the issue's shape) | 0 | - | - | - | 21.78 / 20.3 | 1.00 | - |  |
| dn | vl6 | Cypher [*1..6] count(DISTINCT b) | 0 | - | - | - | 23.42 / 21.06 | 1.00 | - |  |
| dn | vl4typed | Cypher [:R*1..4] count(DISTINCT b) | 0 | - | - | - | 13.83 / 11.28 | 1.00 | - |  |
| dn | vl4where | Cypher [*1..4] WHERE b.kind = 'k1' count(DISTINCT b) | 0 | - | - | - | 23.91 / 20.19 | 1.00 | - |  |
| dn | vl3rows | Cypher [*1..3] RETURN DISTINCT b.id (rows) | 0 | - | - | - | 10.11 / 9.245 | 5999.59 | - |  |
| dn | vl3limit | Cypher [*1..3] RETURN DISTINCT b.id LIMIT 10 | 0 | - | - | - | 0.0199 / 0.0147 | 10.00 | - |  |
| dn | vl2both | Cypher undirected [*1..2] count(DISTINCT b) | 0 | - | - | - | 2.974 / 1.864 | 1.00 | - |  |
| dn | pathcount3 | Cypher [*1..3] count(b) (paths) | 0 | - | - | - | 29.54 / 24.41 | 1.00 | - |  |
| dn | shortest | Cypher shortestPath [*..6] | 0 | - | - | - | 0.0824 / 0.071 | 1.00 | - |  |
| dn | sqltraverse | SQL TRAVERSE out() MAXDEPTH (4 am, 2 dn) | 0 | - | - | - | 1.704 / 1.023 | 1.00 | - |  |
| dn | sqlmatch | SQL MATCH while $depth < (4 am, 2 dn), DISTINCT | 0 | - | - | - | 6.052 / 3.088 | 1.00 | - |  |
| dn | sqlshort | SQL shortestPath() | 0 | - | - | - | 0.0814 / 0.0369 | 1.00 | - |  |

## A/A control (Z vs A), per graph

| graph | figures | with >= 10 clean pairs | CI excludes 1.00 | of those outside [0.97, 1.03] | control |
|---|---|---|---|---|---|
| am | 15 | 0 | 0 | 0 | NOT clean |
| dn | 15 | 0 | 0 | 0 | NOT clean |

## Findings (answers that differ between arms, mismatches against the vertex API, failures; reported, not errors)

- none: every shape returned the same answer digest in every run of a graph, and the REF checks agreed.

**Result: WEAK, not reportable (am hop1: 0 clean pairs on probe-off vs on (need 10); am hop2: 0 clean pairs on probe-off vs on (need 10); am vl2: 0 clean pairs on probe-off vs on (need 10); am vl4: 0 clean pairs on probe-off vs on (need 10); am vl6: 0 clean pairs on probe-off vs on (need 10); am vl4typed: 0 clean pairs on probe-off vs on (need 10); am vl4where: 0 clean pairs on probe-off vs on (need 10); am vl3rows: 0 clean pairs on probe-off vs on (need 10); am vl3limit: 0 clean pairs on probe-off vs on (need 10); am vl2both: 0 clean pairs on probe-off vs on (need 10); am pathcount3: 0 clean pairs on probe-off vs on (need 10); am shortest: 0 clean pairs on probe-off vs on (need 10); am sqltraverse: 0 clean pairs on probe-off vs on (need 10); am sqlmatch: 0 clean pairs on probe-off vs on (need 10); am sqlshort: 0 clean pairs on probe-off vs on (need 10); dn hop1: 0 clean pairs on probe-off vs on (need 10); dn hop2: 0 clean pairs on probe-off vs on (need 10); dn vl2: 0 clean pairs on probe-off vs on (need 10); dn vl4: 0 clean pairs on probe-off vs on (need 10); dn vl6: 0 clean pairs on probe-off vs on (need 10); dn vl4typed: 0 clean pairs on probe-off vs on (need 10); dn vl4where: 0 clean pairs on probe-off vs on (need 10); dn vl3rows: 0 clean pairs on probe-off vs on (need 10); dn vl3limit: 0 clean pairs on probe-off vs on (need 10); dn vl2both: 0 clean pairs on probe-off vs on (need 10); dn pathcount3: 0 clean pairs on probe-off vs on (need 10); dn shortest: 0 clean pairs on probe-off vs on (need 10); dn sqltraverse: 0 clean pairs on probe-off vs on (need 10); dn sqlmatch: 0 clean pairs on probe-off vs on (need 10); dn sqlshort: 0 clean pairs on probe-off vs on (need 10); am A/A control: only 0 of 15 figures have >= 10 clean pairs; dn A/A control: only 0 of 15 figures have >= 10 clean pairs).**
