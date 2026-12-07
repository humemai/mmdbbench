# Own-vector filter pushdown: rules T26 to T29 scored mechanically (n=1 per cell)

Generated 2026-11-08 20:28 KST by own-vector-t26-t29-filter-20261108.py from `results/filter.jsonl` (rows tagged own-vector-20261107-fix9, n=100000, the latest row per key), with the rule text quoted from `PREREGISTRATION.md` and the harness's own `logs/filter-<ds>-report.md` used only as a cross-check. Read only, nothing typed. Runs: `ownvec-sift128-filter` and `ownvec-dbpedia768-filter` (finished, `.done` markers written). Every cell is n=1 (one process, one draw of each allow set): the figures are DESCRIPTIVE under DECISIONS #240 (5 or more runs per arm before any claim of 1.3 times or more), and nothing below is a finding beyond what each rule states.

The pre-registration has no 'reading in advance' sentence for T26 to T29. The rule text is quoted verbatim next to each result instead; the harness's own 'What this does not show' text is in `logs/filter-<ds>-report.md`.

Path classes used here: `scan` (flat arm always; graph and tier arms when `fallback_any_share` is at least 0.5, the T28 threshold), `walk` (graph and tier arms below it), `probe` (IVF, a list probe: the rules have no class for it).

## sift128

Rows read: 214 (distinct keys of the six arms); VOID rows (tier_failures not 0 or segment count outside the layout): 0.

### T26 correctness: **HOLDS**

Rule: T26 correctness. In every row of every arm: zero returned ids outside the allowed set, zero duplicate ids, zero exceptions. The exact paths equal the exact answer: the flat arm has recall10 at least 0.9995 in every filtered cell (0.0005 is 5 of 10000 slots, for float tie flips), and so does every graph (live or sealed) cell whose counted queries all ran the exact scan (`fallback_any_share` at least 0.999). Any violation fails T26 and nothing else is read until it is explained.

- rows read (all six arms, every pattern including `none` and `all`): 214; rows with a returned id outside the allowed set (`violations`), a duplicate id or an exception: 0
- flat exact arm, filtered cells (every pattern except `none`) with recall10 at least 0.9995: 13 of 13
- graph (live) and graph (sealed) cells with `fallback_any_share` at least 0.999 and recall10 at least 0.9995: 22 of 22

### T27 recall at s = 0.5 and 0.1 (graph, sealed, tier default, tier cap 1): **HOLDS** (48 of 48 valid (arm, pattern, ef, s) cells hold; 0 VOID; 0 fail)

Rule: T27 recall. For the four graph-based arms, per pattern and per ef, recall10 at s = 0.5 and at s = 0.1 is at least the unfiltered recall10 of the same arm and ef minus 0.02 (the claim: a filter at 10 percent or more costs the walk nothing). At s below 0.1: no bar; the report gives the path, recall10, p50 and the ratio to the flat exact scan in the same cell, which is what the fallback costs.

| arm | pattern | ef | unfiltered recall10 | s | filtered recall10 | drop | bar (drop at most) | verdict |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 0.9828 | 0.5 | 0.9955 | -0.0127 | 0.02 | HOLDS |
| graph (live) | random | 50 | 0.9828 | 0.1 | 0.9995 | -0.0167 | 0.02 | HOLDS |
| graph (live) | random | 100 | 0.9967 | 0.5 | 0.9997 | -0.0030 | 0.02 | HOLDS |
| graph (live) | random | 100 | 0.9967 | 0.1 | 0.9995 | -0.0028 | 0.02 | HOLDS |
| graph (live) | range | 50 | 0.9828 | 0.5 | 0.9917 | -0.0089 | 0.02 | HOLDS |
| graph (live) | range | 50 | 0.9828 | 0.1 | 0.9992 | -0.0164 | 0.02 | HOLDS |
| graph (live) | range | 100 | 0.9967 | 0.5 | 0.9985 | -0.0018 | 0.02 | HOLDS |
| graph (live) | range | 100 | 0.9967 | 0.1 | 0.9994 | -0.0027 | 0.02 | HOLDS |
| graph (live) | clustered | 50 | 0.9828 | 0.5 | 0.9710 | +0.0118 | 0.02 | HOLDS |
| graph (live) | clustered | 50 | 0.9828 | 0.1 | 0.9952 | -0.0124 | 0.02 | HOLDS |
| graph (live) | clustered | 100 | 0.9967 | 0.5 | 0.9902 | +0.0065 | 0.02 | HOLDS |
| graph (live) | clustered | 100 | 0.9967 | 0.1 | 0.9973 | -0.0006 | 0.02 | HOLDS |
| graph (sealed) | random | 50 | 0.9828 | 0.5 | 0.9955 | -0.0127 | 0.02 | HOLDS |
| graph (sealed) | random | 50 | 0.9828 | 0.1 | 0.9995 | -0.0167 | 0.02 | HOLDS |
| graph (sealed) | random | 100 | 0.9967 | 0.5 | 0.9997 | -0.0030 | 0.02 | HOLDS |
| graph (sealed) | random | 100 | 0.9967 | 0.1 | 0.9995 | -0.0028 | 0.02 | HOLDS |
| graph (sealed) | range | 50 | 0.9828 | 0.5 | 0.9917 | -0.0089 | 0.02 | HOLDS |
| graph (sealed) | range | 50 | 0.9828 | 0.1 | 0.9992 | -0.0164 | 0.02 | HOLDS |
| graph (sealed) | range | 100 | 0.9967 | 0.5 | 0.9985 | -0.0018 | 0.02 | HOLDS |
| graph (sealed) | range | 100 | 0.9967 | 0.1 | 0.9994 | -0.0027 | 0.02 | HOLDS |
| graph (sealed) | clustered | 50 | 0.9828 | 0.5 | 0.9710 | +0.0118 | 0.02 | HOLDS |
| graph (sealed) | clustered | 50 | 0.9828 | 0.1 | 0.9952 | -0.0124 | 0.02 | HOLDS |
| graph (sealed) | clustered | 100 | 0.9967 | 0.5 | 0.9902 | +0.0065 | 0.02 | HOLDS |
| graph (sealed) | clustered | 100 | 0.9967 | 0.1 | 0.9973 | -0.0006 | 0.02 | HOLDS |
| tier default | random | 50 | 0.9972 | 0.5 | 0.9999 | -0.0027 | 0.02 | HOLDS |
| tier default | random | 50 | 0.9972 | 0.1 | 0.9997 | -0.0025 | 0.02 | HOLDS |
| tier default | random | 100 | 0.9995 | 0.5 | 0.9999 | -0.0004 | 0.02 | HOLDS |
| tier default | random | 100 | 0.9995 | 0.1 | 1.0000 | -0.0005 | 0.02 | HOLDS |
| tier default | range | 50 | 0.9972 | 0.5 | 0.9982 | -0.0010 | 0.02 | HOLDS |
| tier default | range | 50 | 0.9972 | 0.1 | 0.9978 | -0.0006 | 0.02 | HOLDS |
| tier default | range | 100 | 0.9995 | 0.5 | 0.9999 | -0.0004 | 0.02 | HOLDS |
| tier default | range | 100 | 0.9995 | 0.1 | 0.9999 | -0.0004 | 0.02 | HOLDS |
| tier default | clustered | 50 | 0.9972 | 0.5 | 0.9946 | +0.0026 | 0.02 | HOLDS |
| tier default | clustered | 50 | 0.9972 | 0.1 | 0.9978 | -0.0006 | 0.02 | HOLDS |
| tier default | clustered | 100 | 0.9995 | 0.5 | 0.9982 | +0.0013 | 0.02 | HOLDS |
| tier default | clustered | 100 | 0.9995 | 0.1 | 0.9995 | +0.0000 | 0.02 | HOLDS |
| tier cap 1 | random | 50 | 0.9829 | 0.5 | 0.9945 | -0.0116 | 0.02 | HOLDS |
| tier cap 1 | random | 50 | 0.9829 | 0.1 | 0.9998 | -0.0169 | 0.02 | HOLDS |
| tier cap 1 | random | 100 | 0.9958 | 0.5 | 0.9996 | -0.0038 | 0.02 | HOLDS |
| tier cap 1 | random | 100 | 0.9958 | 0.1 | 0.9998 | -0.0040 | 0.02 | HOLDS |
| tier cap 1 | range | 50 | 0.9829 | 0.5 | 0.9927 | -0.0098 | 0.02 | HOLDS |
| tier cap 1 | range | 50 | 0.9829 | 0.1 | 0.9998 | -0.0169 | 0.02 | HOLDS |
| tier cap 1 | range | 100 | 0.9958 | 0.5 | 0.9989 | -0.0031 | 0.02 | HOLDS |
| tier cap 1 | range | 100 | 0.9958 | 0.1 | 0.9998 | -0.0040 | 0.02 | HOLDS |
| tier cap 1 | clustered | 50 | 0.9829 | 0.5 | 0.9719 | +0.0110 | 0.02 | HOLDS |
| tier cap 1 | clustered | 50 | 0.9829 | 0.1 | 0.9953 | -0.0124 | 0.02 | HOLDS |
| tier cap 1 | clustered | 100 | 0.9958 | 0.5 | 0.9906 | +0.0052 | 0.02 | HOLDS |
| tier cap 1 | clustered | 100 | 0.9958 | 0.1 | 0.9975 | -0.0017 | 0.02 | HOLDS |

Below s = 0.1 (no bar; path, recall10, p50 and the ratio to the flat exact scan in the same cell):

| arm | pattern | s | ef | path | recall10 | p50 us | flat exact p50 us, same cell | p50 over flat |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 0.01 | 50 | scan | 0.9880 | 1223.2 | 261.9 | 4.67 |
| graph (live) | random | 0.01 | 100 | scan | 1.0000 | 1456.3 | 261.9 | 5.56 |
| graph (live) | random | 0.01 | 200 | scan | 1.0000 | 2575.6 | 261.9 | 9.84 |
| graph (live) | random | 0.001 | 50 | scan | 1.0000 | 1413.9 | 220.3 | 6.42 |
| graph (live) | random | 0.001 | 100 | scan | 1.0000 | 1402.2 | 220.3 | 6.36 |
| graph (live) | random | 0.001 | 200 | scan | 1.0000 | 2507.6 | 220.3 | 11.38 |
| graph (live) | range | 0.01 | 50 | scan | 0.9987 | 1357.3 | 234.7 | 5.78 |
| graph (live) | range | 0.01 | 100 | scan | 1.0000 | 1419.6 | 234.7 | 6.05 |
| graph (live) | range | 0.01 | 200 | scan | 1.0000 | 2534.4 | 234.7 | 10.80 |
| graph (live) | range | 0.001 | 50 | scan | 1.0000 | 1400.7 | 284.7 | 4.92 |
| graph (live) | range | 0.001 | 100 | scan | 1.0000 | 1404.9 | 284.7 | 4.94 |
| graph (live) | range | 0.001 | 200 | scan | 1.0000 | 2507.4 | 284.7 | 8.81 |
| graph (live) | clustered | 0.01 | 50 | scan | 0.9887 | 1408.7 | 256.7 | 5.49 |
| graph (live) | clustered | 0.01 | 100 | scan | 0.9974 | 1436.7 | 256.7 | 5.60 |
| graph (live) | clustered | 0.01 | 200 | scan | 0.9998 | 2480.1 | 256.7 | 9.66 |
| graph (live) | clustered | 0.001 | 50 | scan | 0.9999 | 1399.1 | 221.5 | 6.32 |
| graph (live) | clustered | 0.001 | 100 | scan | 1.0000 | 1401.8 | 221.5 | 6.33 |
| graph (live) | clustered | 0.001 | 200 | scan | 1.0000 | 2513.8 | 221.5 | 11.35 |
| graph (sealed) | random | 0.01 | 50 | scan | 0.9880 | 943.2 | 261.9 | 3.60 |
| graph (sealed) | random | 0.01 | 100 | scan | 1.0000 | 1073.5 | 261.9 | 4.10 |
| graph (sealed) | random | 0.01 | 200 | scan | 1.0000 | 2018.8 | 261.9 | 7.71 |
| graph (sealed) | random | 0.001 | 50 | scan | 1.0000 | 1008.1 | 220.3 | 4.58 |
| graph (sealed) | random | 0.001 | 100 | scan | 1.0000 | 1010.7 | 220.3 | 4.59 |
| graph (sealed) | random | 0.001 | 200 | scan | 1.0000 | 1959.1 | 220.3 | 8.89 |
| graph (sealed) | range | 0.01 | 50 | scan | 0.9987 | 981.4 | 234.7 | 4.18 |
| graph (sealed) | range | 0.01 | 100 | scan | 1.0000 | 1026.6 | 234.7 | 4.37 |
| graph (sealed) | range | 0.01 | 200 | scan | 1.0000 | 1979.7 | 234.7 | 8.43 |
| graph (sealed) | range | 0.001 | 50 | scan | 1.0000 | 1004.3 | 284.7 | 3.53 |
| graph (sealed) | range | 0.001 | 100 | scan | 1.0000 | 1007.9 | 284.7 | 3.54 |
| graph (sealed) | range | 0.001 | 200 | scan | 1.0000 | 1947.2 | 284.7 | 6.84 |
| graph (sealed) | clustered | 0.01 | 50 | scan | 0.9887 | 1028.0 | 256.7 | 4.01 |
| graph (sealed) | clustered | 0.01 | 100 | scan | 0.9974 | 1043.9 | 256.7 | 4.07 |
| graph (sealed) | clustered | 0.01 | 200 | scan | 0.9998 | 1944.3 | 256.7 | 7.58 |
| graph (sealed) | clustered | 0.001 | 50 | scan | 0.9999 | 1001.4 | 221.5 | 4.52 |
| graph (sealed) | clustered | 0.001 | 100 | scan | 1.0000 | 1010.0 | 221.5 | 4.56 |
| graph (sealed) | clustered | 0.001 | 200 | scan | 1.0000 | 1952.8 | 221.5 | 8.82 |
| tier default | random | 0.01 | 50 | scan | 1.0000 | 2726.0 | 261.9 | 10.41 |
| tier default | random | 0.01 | 100 | scan | 1.0000 | 6681.5 | 261.9 | 25.51 |
| tier default | random | 0.01 | 200 | scan | 1.0000 | 12801.3 | 261.9 | 48.88 |
| tier default | random | 0.001 | 50 | scan | 1.0000 | 2669.1 | 220.3 | 12.12 |
| tier default | random | 0.001 | 100 | scan | 1.0000 | 6545.5 | 220.3 | 29.71 |
| tier default | random | 0.001 | 200 | scan | 1.0000 | 12672.1 | 220.3 | 57.52 |
| tier default | range | 0.01 | 50 | scan | 0.9900 | 2620.7 | 234.7 | 11.16 |
| tier default | range | 0.01 | 100 | scan | 0.9995 | 6430.8 | 234.7 | 27.40 |
| tier default | range | 0.01 | 200 | scan | 1.0000 | 12524.9 | 234.7 | 53.36 |
| tier default | range | 0.001 | 50 | scan | 1.0000 | 2659.3 | 284.7 | 9.34 |
| tier default | range | 0.001 | 100 | scan | 1.0000 | 6496.9 | 284.7 | 22.82 |
| tier default | range | 0.001 | 200 | scan | 1.0000 | 12707.8 | 284.7 | 44.64 |
| tier default | clustered | 0.01 | 50 | scan | 0.9975 | 2659.8 | 256.7 | 10.36 |
| tier default | clustered | 0.01 | 100 | scan | 0.9999 | 6528.1 | 256.7 | 25.43 |
| tier default | clustered | 0.01 | 200 | scan | 1.0000 | 12506.0 | 256.7 | 48.73 |
| tier default | clustered | 0.001 | 50 | scan | 1.0000 | 2663.6 | 221.5 | 12.02 |
| tier default | clustered | 0.001 | 100 | scan | 1.0000 | 6482.2 | 221.5 | 29.26 |
| tier default | clustered | 0.001 | 200 | scan | 1.0000 | 12642.1 | 221.5 | 57.07 |
| tier cap 1 | random | 0.01 | 50 | walk | 0.9860 | 981.8 | 261.9 | 3.75 |
| tier cap 1 | random | 0.01 | 100 | scan | 1.0000 | 1212.3 | 261.9 | 4.63 |
| tier cap 1 | random | 0.01 | 200 | scan | 1.0000 | 2080.0 | 261.9 | 7.94 |
| tier cap 1 | random | 0.001 | 50 | scan | 1.0000 | 1057.1 | 220.3 | 4.80 |
| tier cap 1 | random | 0.001 | 100 | scan | 1.0000 | 1118.7 | 220.3 | 5.08 |
| tier cap 1 | random | 0.001 | 200 | scan | 1.0000 | 2020.9 | 220.3 | 9.17 |
| tier cap 1 | range | 0.01 | 50 | scan | 0.9987 | 1033.3 | 234.7 | 4.40 |
| tier cap 1 | range | 0.01 | 100 | scan | 1.0000 | 1084.8 | 234.7 | 4.62 |
| tier cap 1 | range | 0.01 | 200 | scan | 1.0000 | 2048.8 | 234.7 | 8.73 |
| tier cap 1 | range | 0.001 | 50 | scan | 1.0000 | 1064.4 | 284.7 | 3.74 |
| tier cap 1 | range | 0.001 | 100 | scan | 1.0000 | 1037.0 | 284.7 | 3.64 |
| tier cap 1 | range | 0.001 | 200 | scan | 1.0000 | 2018.1 | 284.7 | 7.09 |
| tier cap 1 | clustered | 0.01 | 50 | scan | 0.9906 | 1068.1 | 256.7 | 4.16 |
| tier cap 1 | clustered | 0.01 | 100 | scan | 0.9975 | 1077.2 | 256.7 | 4.20 |
| tier cap 1 | clustered | 0.01 | 200 | scan | 1.0000 | 2008.9 | 256.7 | 7.83 |
| tier cap 1 | clustered | 0.001 | 50 | scan | 0.9997 | 1074.0 | 221.5 | 4.85 |
| tier cap 1 | clustered | 0.001 | 100 | scan | 1.0000 | 1038.7 | 221.5 | 4.69 |
| tier cap 1 | clustered | 0.001 | 200 | scan | 1.0000 | 2029.4 | 221.5 | 9.16 |

### T28 p50 at s = 0.01: **FAILS** (35 of 36 valid (arm, pattern, ef) cells hold; 0 VOID; 1 fail)

Rule: T28 latency. At s = 0.01, per graph-based arm, pattern and ef: p50 is at most 3.0 times the unfiltered p50 of the same arm and ef, OR the index ran its exact scan (`fallback_any_share` at least 0.5), in which case the scan's p50 is reported beside the flat exact p50. Break-even, computed by the report from the rows (A* = unfiltered graph p50 divided by the flat exact p50 per id; s* = A* / n): enumerating only the allowed ids beats one beam search below A* ids. The build-cost note puts one scan equal to one beam at about 4000 rows on sift128 and 4900 on dbpedia768, which at n = 100000 is s* of about 0.04 and 0.049; the report prints A* and s* per ef next to those two numbers. The harness cannot enumerate: every fallback tests all n ids, so A* describes what an engine-style pre-filter plan (score the allow-list directly) could do, not what these indexes do.

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | `fallback_any_share` | path | flat exact p50 us, same cell | verdict |
|---|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 121.9 | 1223.2 | 10.03 | 0.515 | scan | 261.9 | HOLDS |
| graph (live) | random | 100 | 215.9 | 1456.3 | 6.75 | 1.000 | scan | 261.9 | HOLDS |
| graph (live) | random | 200 | 386.1 | 2575.6 | 6.67 | 1.000 | scan | 261.9 | HOLDS |
| graph (live) | range | 50 | 121.9 | 1357.3 | 11.14 | 0.680 | scan | 234.7 | HOLDS |
| graph (live) | range | 100 | 215.9 | 1419.6 | 6.58 | 0.955 | scan | 234.7 | HOLDS |
| graph (live) | range | 200 | 386.1 | 2534.4 | 6.56 | 1.000 | scan | 234.7 | HOLDS |
| graph (live) | clustered | 50 | 121.9 | 1408.7 | 11.56 | 0.740 | scan | 256.7 | HOLDS |
| graph (live) | clustered | 100 | 215.9 | 1436.7 | 6.66 | 0.795 | scan | 256.7 | HOLDS |
| graph (live) | clustered | 200 | 386.1 | 2480.1 | 6.42 | 0.745 | scan | 256.7 | HOLDS |
| graph (sealed) | random | 50 | 99.2 | 943.2 | 9.50 | 0.515 | scan | 261.9 | HOLDS |
| graph (sealed) | random | 100 | 179.3 | 1073.5 | 5.99 | 1.000 | scan | 261.9 | HOLDS |
| graph (sealed) | random | 200 | 326.0 | 2018.8 | 6.19 | 1.000 | scan | 261.9 | HOLDS |
| graph (sealed) | range | 50 | 99.2 | 981.4 | 9.89 | 0.680 | scan | 234.7 | HOLDS |
| graph (sealed) | range | 100 | 179.3 | 1026.6 | 5.72 | 0.955 | scan | 234.7 | HOLDS |
| graph (sealed) | range | 200 | 326.0 | 1979.7 | 6.07 | 1.000 | scan | 234.7 | HOLDS |
| graph (sealed) | clustered | 50 | 99.2 | 1028.0 | 10.36 | 0.740 | scan | 256.7 | HOLDS |
| graph (sealed) | clustered | 100 | 179.3 | 1043.9 | 5.82 | 0.795 | scan | 256.7 | HOLDS |
| graph (sealed) | clustered | 200 | 326.0 | 1944.3 | 5.96 | 0.745 | scan | 256.7 | HOLDS |
| tier default | random | 50 | 442.9 | 2726.0 | 6.15 | 1.000 | scan | 261.9 | HOLDS |
| tier default | random | 100 | 794.3 | 6681.5 | 8.41 | 1.000 | scan | 261.9 | HOLDS |
| tier default | random | 200 | 1349.5 | 12801.3 | 9.49 | 1.000 | scan | 261.9 | HOLDS |
| tier default | range | 50 | 442.9 | 2620.7 | 5.92 | 1.000 | scan | 234.7 | HOLDS |
| tier default | range | 100 | 794.3 | 6430.8 | 8.10 | 1.000 | scan | 234.7 | HOLDS |
| tier default | range | 200 | 1349.5 | 12524.9 | 9.28 | 1.000 | scan | 234.7 | HOLDS |
| tier default | clustered | 50 | 442.9 | 2659.8 | 6.00 | 0.840 | scan | 256.7 | HOLDS |
| tier default | clustered | 100 | 794.3 | 6528.1 | 8.22 | 1.000 | scan | 256.7 | HOLDS |
| tier default | clustered | 200 | 1349.5 | 12506.0 | 9.27 | 0.640 | scan | 256.7 | HOLDS |
| tier cap 1 | random | 50 | 101.1 | 981.8 | 9.71 | 0.470 | walk | n/a | FAILS |
| tier cap 1 | random | 100 | 190.0 | 1212.3 | 6.38 | 1.000 | scan | 261.9 | HOLDS |
| tier cap 1 | random | 200 | 336.7 | 2080.0 | 6.18 | 1.000 | scan | 261.9 | HOLDS |
| tier cap 1 | range | 50 | 101.1 | 1033.3 | 10.22 | 0.680 | scan | 234.7 | HOLDS |
| tier cap 1 | range | 100 | 190.0 | 1084.8 | 5.71 | 0.960 | scan | 234.7 | HOLDS |
| tier cap 1 | range | 200 | 336.7 | 2048.8 | 6.08 | 1.000 | scan | 234.7 | HOLDS |
| tier cap 1 | clustered | 50 | 101.1 | 1068.1 | 10.57 | 0.745 | scan | 256.7 | HOLDS |
| tier cap 1 | clustered | 100 | 190.0 | 1077.2 | 5.67 | 0.800 | scan | 256.7 | HOLDS |
| tier cap 1 | clustered | 200 | 336.7 | 2008.9 | 5.97 | 0.740 | scan | 256.7 | HOLDS |

Break-even (A* = unfiltered graph p50 divided by the flat exact p50 per id; s* = A* / n), computed from the rows:

- flat exact unfiltered p50 2825.5 us over n = 100000: 28.3 ns per id; the build-cost note's break-even for this dataset: about 4000 ids, s* about 0.040

| arm | ef | unfiltered p50 us | A* ids | s* |
|---|---|---|---|---|
| graph (live) | 50 | 121.9 | 4314 | 0.0431 |
| graph (live) | 100 | 215.9 | 7640 | 0.0764 |
| graph (live) | 200 | 386.1 | 13665 | 0.1366 |
| graph (sealed) | 50 | 99.2 | 3513 | 0.0351 |
| graph (sealed) | 100 | 179.3 | 6347 | 0.0635 |
| graph (sealed) | 200 | 326.0 | 11539 | 0.1154 |
| tier default | 50 | 442.9 | 15677 | 0.1568 |
| tier default | 100 | 794.3 | 28111 | 0.2811 |
| tier default | 200 | 1349.5 | 47760 | 0.4776 |
| tier cap 1 | 50 | 101.1 | 3578 | 0.0358 |
| tier cap 1 | 100 | 190.0 | 6725 | 0.0672 |
| tier cap 1 | 200 | 336.7 | 11917 | 0.1192 |

### T29 the engine's thresholds: DESCRIPTIVE (no bar)

Rule: T29 the engine's thresholds. The engine plans a direct scoring of the allow-list at or below selectivity 0.2 (0.05 on the PQ path) and otherwise walks with a bits filter (`LSMVectorIndex.preFilterPlan`, `GlobalConfiguration` 1453 to 1488; the 0.05 sits below a measured crossover of 6 to 7 percent on a 20,000-vector 128-d index). The report gives, per pattern and s, the arm and ef with the lowest p50 among valid rows with recall10 at least 0.95, whether that path is a scan or a walk, the largest s at which a scan is best and the smallest s above it where a walk is best, and sets them beside 0.2 and 0.05. Descriptive, no bar.

| pattern | s | best arm (valid, recall10 at least 0.95) | ef or nprobe | recall10 | p50 us | class | runner-up (other arm, p50 us) | within 1.3x |
|---|---|---|---|---|---|---|---|---|
| random | 0.5 | graph (sealed) | 50 | 0.9955 | 178.5 | walk | tier cap 1, 184.9 | yes |
| random | 0.1 | ivf | 64 | 0.9560 | 117.5 | probe | graph (sealed), 610.0 | no |
| random | 0.01 | ivf | 128 | 0.9571 | 101.1 | probe | flat exact, 261.9 | no |
| random | 0.001 | ivf | 128 | 0.9999 | 189.5 | probe | flat exact, 220.3 | yes |
| range | 0.5 | graph (sealed) | 50 | 0.9917 | 172.9 | walk | tier cap 1, 179.8 | yes |
| range | 0.1 | ivf | 64 | 0.9613 | 115.3 | probe | flat exact, 477.9 | no |
| range | 0.01 | flat exact | 0 | 1.0000 | 234.7 | scan | graph (sealed), 981.4 | no |
| range | 0.001 | ivf | 64 | 0.9999 | 188.8 | probe | flat exact, 284.7 | no |
| clustered | 0.5 | ivf | 128 | 0.9543 | 163.2 | probe | graph (sealed), 389.7 | no |
| clustered | 0.1 | flat exact | 0 | 1.0000 | 724.8 | scan | graph (sealed), 1461.3 | no |
| clustered | 0.01 | flat exact | 0 | 1.0000 | 256.7 | scan | graph (sealed), 1028.0 | no |
| clustered | 0.001 | flat exact | 0 | 1.0000 | 221.5 | scan | graph (sealed), 1001.4 | no |

Per pattern, the classes of the best path (the engine plans a direct scoring of the allow-list at or below s = 0.2, and at or below 0.05 on the PQ path):

- random: best path is a scan at s in none, a graph walk at s in [0.5], an IVF probe at s in [0.001, 0.01, 0.1]; no cell where a scan is best
- range: best path is a scan at s in [0.01], a graph walk at s in [0.5], an IVF probe at s in [0.001, 0.1]; largest s with a scan best 0.01, smallest s above it with a walk best 0.5
- clustered: best path is a scan at s in [0.001, 0.01, 0.1], a graph walk at s in none, an IVF probe at s in [0.5]; largest s with a scan best 0.1, no walk-best cell above it

The rule names two classes (scan, walk). The IVF arm is a list probe and is its own class here (probe): where it is the best arm the cell is neither a scan nor a walk, so it is left out of the largest-s-with-a-scan and smallest-s-with-a-walk statements above. The harness report counted a probe cell as a walk; that difference is not scored.

Cells where the best path and the runner-up are within 1.3 times (a claim in either direction needs repeats, DECISIONS #240):

- random s=0.5: graph (sealed) 178.5 us against tier cap 1 184.9 us
- random s=0.001: ivf 189.5 us against flat exact 220.3 us
- range s=0.5: graph (sealed) 172.9 us against tier cap 1 179.8 us

### Cross-check against the harness's own report

- verdict words of `logs/filter-sift128-report.md` against this script: T26 harness HOLDS / here HOLDS; T27 harness HOLDS / here HOLDS; T28 harness FAILS / here FAILS; VOID rows harness 0 / here 0
- T27 cells (arm x pattern x ef): harness table 24, here 24, cells with a different verdict 0
- T28 cells (arm x pattern x ef): harness table 36, here 36, cells with a different verdict 0
- cross-check result: agrees on every item above

T28 failing cells, sift128 (ratio above 3.0 and `fallback_any_share` below 0.5):

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | `fallback_any_share` |
|---|---|---|---|---|---|---|
| tier cap 1 | random | 50 | 101.1 | 981.8 | 9.71 | 0.470 |

## dbpedia768

Rows read: 214 (distinct keys of the six arms); VOID rows (tier_failures not 0 or segment count outside the layout): 0.

### T26 correctness: **HOLDS**

Rule: T26 correctness. In every row of every arm: zero returned ids outside the allowed set, zero duplicate ids, zero exceptions. The exact paths equal the exact answer: the flat arm has recall10 at least 0.9995 in every filtered cell (0.0005 is 5 of 10000 slots, for float tie flips), and so does every graph (live or sealed) cell whose counted queries all ran the exact scan (`fallback_any_share` at least 0.999). Any violation fails T26 and nothing else is read until it is explained.

- rows read (all six arms, every pattern including `none` and `all`): 214; rows with a returned id outside the allowed set (`violations`), a duplicate id or an exception: 0
- flat exact arm, filtered cells (every pattern except `none`) with recall10 at least 0.9995: 13 of 13
- graph (live) and graph (sealed) cells with `fallback_any_share` at least 0.999 and recall10 at least 0.9995: 24 of 24

### T27 recall at s = 0.5 and 0.1 (graph, sealed, tier default, tier cap 1): **FAILS** (41 of 48 valid (arm, pattern, ef, s) cells hold; 0 VOID; 7 fail)

Rule: T27 recall. For the four graph-based arms, per pattern and per ef, recall10 at s = 0.5 and at s = 0.1 is at least the unfiltered recall10 of the same arm and ef minus 0.02 (the claim: a filter at 10 percent or more costs the walk nothing). At s below 0.1: no bar; the report gives the path, recall10, p50 and the ratio to the flat exact scan in the same cell, which is what the fallback costs.

| arm | pattern | ef | unfiltered recall10 | s | filtered recall10 | drop | bar (drop at most) | verdict |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 0.9598 | 0.5 | 0.9797 | -0.0199 | 0.02 | HOLDS |
| graph (live) | random | 50 | 0.9598 | 0.1 | 0.9867 | -0.0269 | 0.02 | HOLDS |
| graph (live) | random | 100 | 0.9841 | 0.5 | 0.9935 | -0.0094 | 0.02 | HOLDS |
| graph (live) | random | 100 | 0.9841 | 0.1 | 0.9867 | -0.0026 | 0.02 | HOLDS |
| graph (live) | range | 50 | 0.9598 | 0.5 | 0.9747 | -0.0149 | 0.02 | HOLDS |
| graph (live) | range | 50 | 0.9598 | 0.1 | 0.9813 | -0.0215 | 0.02 | HOLDS |
| graph (live) | range | 100 | 0.9841 | 0.5 | 0.9906 | -0.0065 | 0.02 | HOLDS |
| graph (live) | range | 100 | 0.9841 | 0.1 | 0.9813 | +0.0028 | 0.02 | HOLDS |
| graph (live) | clustered | 50 | 0.9598 | 0.5 | 0.9800 | -0.0202 | 0.02 | HOLDS |
| graph (live) | clustered | 50 | 0.9598 | 0.1 | 0.9273 | +0.0325 | 0.02 | FAILS |
| graph (live) | clustered | 100 | 0.9841 | 0.5 | 0.9899 | -0.0058 | 0.02 | HOLDS |
| graph (live) | clustered | 100 | 0.9841 | 0.1 | 0.9445 | +0.0396 | 0.02 | FAILS |
| graph (sealed) | random | 50 | 0.9598 | 0.5 | 0.9797 | -0.0199 | 0.02 | HOLDS |
| graph (sealed) | random | 50 | 0.9598 | 0.1 | 0.9867 | -0.0269 | 0.02 | HOLDS |
| graph (sealed) | random | 100 | 0.9841 | 0.5 | 0.9935 | -0.0094 | 0.02 | HOLDS |
| graph (sealed) | random | 100 | 0.9841 | 0.1 | 0.9867 | -0.0026 | 0.02 | HOLDS |
| graph (sealed) | range | 50 | 0.9598 | 0.5 | 0.9747 | -0.0149 | 0.02 | HOLDS |
| graph (sealed) | range | 50 | 0.9598 | 0.1 | 0.9813 | -0.0215 | 0.02 | HOLDS |
| graph (sealed) | range | 100 | 0.9841 | 0.5 | 0.9906 | -0.0065 | 0.02 | HOLDS |
| graph (sealed) | range | 100 | 0.9841 | 0.1 | 0.9813 | +0.0028 | 0.02 | HOLDS |
| graph (sealed) | clustered | 50 | 0.9598 | 0.5 | 0.9800 | -0.0202 | 0.02 | HOLDS |
| graph (sealed) | clustered | 50 | 0.9598 | 0.1 | 0.9273 | +0.0325 | 0.02 | FAILS |
| graph (sealed) | clustered | 100 | 0.9841 | 0.5 | 0.9899 | -0.0058 | 0.02 | HOLDS |
| graph (sealed) | clustered | 100 | 0.9841 | 0.1 | 0.9445 | +0.0396 | 0.02 | FAILS |
| tier default | random | 50 | 0.9870 | 0.5 | 0.9937 | -0.0067 | 0.02 | HOLDS |
| tier default | random | 50 | 0.9870 | 0.1 | 0.9912 | -0.0042 | 0.02 | HOLDS |
| tier default | random | 100 | 0.9953 | 0.5 | 0.9984 | -0.0031 | 0.02 | HOLDS |
| tier default | random | 100 | 0.9953 | 0.1 | 0.9983 | -0.0030 | 0.02 | HOLDS |
| tier default | range | 50 | 0.9870 | 0.5 | 0.9927 | -0.0057 | 0.02 | HOLDS |
| tier default | range | 50 | 0.9870 | 0.1 | 0.9864 | +0.0006 | 0.02 | HOLDS |
| tier default | range | 100 | 0.9953 | 0.5 | 0.9979 | -0.0026 | 0.02 | HOLDS |
| tier default | range | 100 | 0.9953 | 0.1 | 0.9973 | -0.0020 | 0.02 | HOLDS |
| tier default | clustered | 50 | 0.9870 | 0.5 | 0.9915 | -0.0045 | 0.02 | HOLDS |
| tier default | clustered | 50 | 0.9870 | 0.1 | 0.9630 | +0.0240 | 0.02 | FAILS |
| tier default | clustered | 100 | 0.9953 | 0.5 | 0.9972 | -0.0019 | 0.02 | HOLDS |
| tier default | clustered | 100 | 0.9953 | 0.1 | 0.9886 | +0.0067 | 0.02 | HOLDS |
| tier cap 1 | random | 50 | 0.9611 | 0.5 | 0.9782 | -0.0171 | 0.02 | HOLDS |
| tier cap 1 | random | 50 | 0.9611 | 0.1 | 0.9835 | -0.0224 | 0.02 | HOLDS |
| tier cap 1 | random | 100 | 0.9840 | 0.5 | 0.9920 | -0.0080 | 0.02 | HOLDS |
| tier cap 1 | random | 100 | 0.9840 | 0.1 | 0.9835 | +0.0005 | 0.02 | HOLDS |
| tier cap 1 | range | 50 | 0.9611 | 0.5 | 0.9778 | -0.0167 | 0.02 | HOLDS |
| tier cap 1 | range | 50 | 0.9611 | 0.1 | 0.9868 | -0.0257 | 0.02 | HOLDS |
| tier cap 1 | range | 100 | 0.9840 | 0.5 | 0.9905 | -0.0065 | 0.02 | HOLDS |
| tier cap 1 | range | 100 | 0.9840 | 0.1 | 0.9869 | -0.0029 | 0.02 | HOLDS |
| tier cap 1 | clustered | 50 | 0.9611 | 0.5 | 0.9766 | -0.0155 | 0.02 | HOLDS |
| tier cap 1 | clustered | 50 | 0.9611 | 0.1 | 0.9245 | +0.0366 | 0.02 | FAILS |
| tier cap 1 | clustered | 100 | 0.9840 | 0.5 | 0.9886 | -0.0046 | 0.02 | HOLDS |
| tier cap 1 | clustered | 100 | 0.9840 | 0.1 | 0.9432 | +0.0408 | 0.02 | FAILS |

Below s = 0.1 (no bar; path, recall10, p50 and the ratio to the flat exact scan in the same cell):

| arm | pattern | s | ef | path | recall10 | p50 us | flat exact p50 us, same cell | p50 over flat |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 0.01 | 50 | walk | 0.9253 | 2382.6 | 415.2 | 5.74 |
| graph (live) | random | 0.01 | 100 | scan | 1.0000 | 2935.7 | 415.2 | 7.07 |
| graph (live) | random | 0.01 | 200 | scan | 1.0000 | 5321.5 | 415.2 | 12.82 |
| graph (live) | random | 0.001 | 50 | scan | 1.0000 | 2752.1 | 303.6 | 9.06 |
| graph (live) | random | 0.001 | 100 | scan | 1.0000 | 2737.8 | 303.6 | 9.02 |
| graph (live) | random | 0.001 | 200 | scan | 1.0000 | 5058.4 | 303.6 | 16.66 |
| graph (live) | range | 0.01 | 50 | scan | 0.9382 | 2879.6 | 379.0 | 7.60 |
| graph (live) | range | 0.01 | 100 | scan | 1.0000 | 2881.6 | 379.0 | 7.60 |
| graph (live) | range | 0.01 | 200 | scan | 1.0000 | 5228.8 | 379.0 | 13.80 |
| graph (live) | range | 0.001 | 50 | scan | 1.0000 | 2742.6 | 256.7 | 10.69 |
| graph (live) | range | 0.001 | 100 | scan | 1.0000 | 2733.4 | 256.7 | 10.65 |
| graph (live) | range | 0.001 | 200 | scan | 1.0000 | 5044.1 | 256.7 | 19.65 |
| graph (live) | clustered | 0.01 | 50 | scan | 0.9615 | 3001.1 | 407.1 | 7.37 |
| graph (live) | clustered | 0.01 | 100 | scan | 0.9951 | 2960.7 | 407.1 | 7.27 |
| graph (live) | clustered | 0.01 | 200 | scan | 0.9993 | 5345.4 | 407.1 | 13.13 |
| graph (live) | clustered | 0.001 | 50 | scan | 1.0000 | 2739.6 | 339.4 | 8.07 |
| graph (live) | clustered | 0.001 | 100 | scan | 1.0000 | 2742.9 | 339.4 | 8.08 |
| graph (live) | clustered | 0.001 | 200 | scan | 1.0000 | 5056.8 | 339.4 | 14.90 |
| graph (sealed) | random | 0.01 | 50 | walk | 0.9253 | 2247.0 | 415.2 | 5.41 |
| graph (sealed) | random | 0.01 | 100 | scan | 1.0000 | 2578.6 | 415.2 | 6.21 |
| graph (sealed) | random | 0.01 | 200 | scan | 1.0000 | 4830.1 | 415.2 | 11.63 |
| graph (sealed) | random | 0.001 | 50 | scan | 1.0000 | 2350.2 | 303.6 | 7.74 |
| graph (sealed) | random | 0.001 | 100 | scan | 1.0000 | 2348.9 | 303.6 | 7.74 |
| graph (sealed) | random | 0.001 | 200 | scan | 1.0000 | 4530.9 | 303.6 | 14.92 |
| graph (sealed) | range | 0.01 | 50 | scan | 0.9382 | 2486.0 | 379.0 | 6.56 |
| graph (sealed) | range | 0.01 | 100 | scan | 1.0000 | 2504.7 | 379.0 | 6.61 |
| graph (sealed) | range | 0.01 | 200 | scan | 1.0000 | 4710.5 | 379.0 | 12.43 |
| graph (sealed) | range | 0.001 | 50 | scan | 1.0000 | 2342.0 | 256.7 | 9.12 |
| graph (sealed) | range | 0.001 | 100 | scan | 1.0000 | 2336.8 | 256.7 | 9.10 |
| graph (sealed) | range | 0.001 | 200 | scan | 1.0000 | 4509.0 | 256.7 | 17.57 |
| graph (sealed) | clustered | 0.01 | 50 | scan | 0.9615 | 2616.7 | 407.1 | 6.43 |
| graph (sealed) | clustered | 0.01 | 100 | scan | 0.9951 | 2598.0 | 407.1 | 6.38 |
| graph (sealed) | clustered | 0.01 | 200 | scan | 0.9993 | 4834.3 | 407.1 | 11.87 |
| graph (sealed) | clustered | 0.001 | 50 | scan | 1.0000 | 2344.1 | 339.4 | 6.91 |
| graph (sealed) | clustered | 0.001 | 100 | scan | 1.0000 | 2346.4 | 339.4 | 6.91 |
| graph (sealed) | clustered | 0.001 | 200 | scan | 1.0000 | 4530.7 | 339.4 | 13.35 |
| tier default | random | 0.01 | 50 | scan | 1.0000 | 6834.2 | 415.2 | 16.46 |
| tier default | random | 0.01 | 100 | scan | 1.0000 | 13657.8 | 415.2 | 32.89 |
| tier default | random | 0.01 | 200 | scan | 1.0000 | 27518.6 | 415.2 | 66.27 |
| tier default | random | 0.001 | 50 | scan | 1.0000 | 6495.3 | 303.6 | 21.39 |
| tier default | random | 0.001 | 100 | scan | 1.0000 | 13293.3 | 303.6 | 43.79 |
| tier default | random | 0.001 | 200 | scan | 1.0000 | 27284.7 | 303.6 | 89.87 |
| tier default | range | 0.01 | 50 | scan | 0.9378 | 6392.0 | 379.0 | 16.87 |
| tier default | range | 0.01 | 100 | scan | 0.9868 | 13131.7 | 379.0 | 34.65 |
| tier default | range | 0.01 | 200 | scan | 0.9992 | 27163.5 | 379.0 | 71.67 |
| tier default | range | 0.001 | 50 | scan | 1.0000 | 6491.1 | 256.7 | 25.29 |
| tier default | range | 0.001 | 100 | scan | 1.0000 | 13249.7 | 256.7 | 51.62 |
| tier default | range | 0.001 | 200 | scan | 1.0000 | 27214.4 | 256.7 | 106.03 |
| tier default | clustered | 0.01 | 50 | scan | 0.9970 | 6864.9 | 407.1 | 16.86 |
| tier default | clustered | 0.01 | 100 | scan | 0.9996 | 13596.4 | 407.1 | 33.40 |
| tier default | clustered | 0.01 | 200 | scan | 1.0000 | 27342.5 | 407.1 | 67.16 |
| tier default | clustered | 0.001 | 50 | scan | 1.0000 | 6494.9 | 339.4 | 19.14 |
| tier default | clustered | 0.001 | 100 | scan | 1.0000 | 13273.8 | 339.4 | 39.12 |
| tier default | clustered | 0.001 | 200 | scan | 1.0000 | 27070.8 | 339.4 | 79.77 |
| tier cap 1 | random | 0.01 | 50 | walk | 0.9210 | 2228.0 | 415.2 | 5.37 |
| tier cap 1 | random | 0.01 | 100 | scan | 1.0000 | 2589.5 | 415.2 | 6.24 |
| tier cap 1 | random | 0.01 | 200 | scan | 1.0000 | 4841.8 | 415.2 | 11.66 |
| tier cap 1 | random | 0.001 | 50 | scan | 1.0000 | 2362.4 | 303.6 | 7.78 |
| tier cap 1 | random | 0.001 | 100 | scan | 1.0000 | 2363.6 | 303.6 | 7.79 |
| tier cap 1 | random | 0.001 | 200 | scan | 1.0000 | 4551.9 | 303.6 | 14.99 |
| tier cap 1 | range | 0.01 | 50 | scan | 0.9485 | 2572.0 | 379.0 | 6.79 |
| tier cap 1 | range | 0.01 | 100 | scan | 1.0000 | 2569.8 | 379.0 | 6.78 |
| tier cap 1 | range | 0.01 | 200 | scan | 1.0000 | 4797.5 | 379.0 | 12.66 |
| tier cap 1 | range | 0.001 | 50 | scan | 1.0000 | 2354.7 | 256.7 | 9.17 |
| tier cap 1 | range | 0.001 | 100 | scan | 1.0000 | 2356.2 | 256.7 | 9.18 |
| tier cap 1 | range | 0.001 | 200 | scan | 1.0000 | 4536.7 | 256.7 | 17.68 |
| tier cap 1 | clustered | 0.01 | 50 | scan | 0.9631 | 2626.2 | 407.1 | 6.45 |
| tier cap 1 | clustered | 0.01 | 100 | scan | 0.9952 | 2619.7 | 407.1 | 6.43 |
| tier cap 1 | clustered | 0.01 | 200 | scan | 0.9996 | 4863.0 | 407.1 | 11.94 |
| tier cap 1 | clustered | 0.001 | 50 | scan | 1.0000 | 2363.7 | 339.4 | 6.97 |
| tier cap 1 | clustered | 0.001 | 100 | scan | 1.0000 | 2359.4 | 339.4 | 6.95 |
| tier cap 1 | clustered | 0.001 | 200 | scan | 1.0000 | 4561.5 | 339.4 | 13.44 |

### T28 p50 at s = 0.01: **FAILS** (33 of 36 valid (arm, pattern, ef) cells hold; 0 VOID; 3 fail)

Rule: T28 latency. At s = 0.01, per graph-based arm, pattern and ef: p50 is at most 3.0 times the unfiltered p50 of the same arm and ef, OR the index ran its exact scan (`fallback_any_share` at least 0.5), in which case the scan's p50 is reported beside the flat exact p50. Break-even, computed by the report from the rows (A* = unfiltered graph p50 divided by the flat exact p50 per id; s* = A* / n): enumerating only the allowed ids beats one beam search below A* ids. The build-cost note puts one scan equal to one beam at about 4000 rows on sift128 and 4900 on dbpedia768, which at n = 100000 is s* of about 0.04 and 0.049; the report prints A* and s* per ef next to those two numbers. The harness cannot enumerate: every fallback tests all n ids, so A* describes what an engine-style pre-filter plan (score the allow-list directly) could do, not what these indexes do.

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | `fallback_any_share` | path | flat exact p50 us, same cell | verdict |
|---|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 433.8 | 2382.6 | 5.49 | 0.440 | walk | n/a | FAILS |
| graph (live) | random | 100 | 764.2 | 2935.7 | 3.84 | 1.000 | scan | 415.2 | HOLDS |
| graph (live) | random | 200 | 1368.6 | 5321.5 | 3.89 | 1.000 | scan | 415.2 | HOLDS |
| graph (live) | range | 50 | 433.8 | 2879.6 | 6.64 | 0.530 | scan | 379.0 | HOLDS |
| graph (live) | range | 100 | 764.2 | 2881.6 | 3.77 | 1.000 | scan | 379.0 | HOLDS |
| graph (live) | range | 200 | 1368.6 | 5228.8 | 3.82 | 1.000 | scan | 379.0 | HOLDS |
| graph (live) | clustered | 50 | 433.8 | 3001.1 | 6.92 | 0.670 | scan | 407.1 | HOLDS |
| graph (live) | clustered | 100 | 764.2 | 2960.7 | 3.87 | 0.850 | scan | 407.1 | HOLDS |
| graph (live) | clustered | 200 | 1368.6 | 5345.4 | 3.91 | 0.850 | scan | 407.1 | HOLDS |
| graph (sealed) | random | 50 | 407.5 | 2247.0 | 5.51 | 0.440 | walk | n/a | FAILS |
| graph (sealed) | random | 100 | 715.4 | 2578.6 | 3.60 | 1.000 | scan | 415.2 | HOLDS |
| graph (sealed) | random | 200 | 1285.3 | 4830.1 | 3.76 | 1.000 | scan | 415.2 | HOLDS |
| graph (sealed) | range | 50 | 407.5 | 2486.0 | 6.10 | 0.530 | scan | 379.0 | HOLDS |
| graph (sealed) | range | 100 | 715.4 | 2504.7 | 3.50 | 1.000 | scan | 379.0 | HOLDS |
| graph (sealed) | range | 200 | 1285.3 | 4710.5 | 3.66 | 1.000 | scan | 379.0 | HOLDS |
| graph (sealed) | clustered | 50 | 407.5 | 2616.7 | 6.42 | 0.670 | scan | 407.1 | HOLDS |
| graph (sealed) | clustered | 100 | 715.4 | 2598.0 | 3.63 | 0.850 | scan | 407.1 | HOLDS |
| graph (sealed) | clustered | 200 | 1285.3 | 4834.3 | 3.76 | 0.850 | scan | 407.1 | HOLDS |
| tier default | random | 50 | 2155.6 | 6834.2 | 3.17 | 1.000 | scan | 415.2 | HOLDS |
| tier default | random | 100 | 3661.9 | 13657.8 | 3.73 | 1.000 | scan | 415.2 | HOLDS |
| tier default | random | 200 | 6287.0 | 27518.6 | 4.38 | 1.000 | scan | 415.2 | HOLDS |
| tier default | range | 50 | 2155.6 | 6392.0 | 2.97 | 1.000 | scan | 379.0 | HOLDS |
| tier default | range | 100 | 3661.9 | 13131.7 | 3.59 | 1.000 | scan | 379.0 | HOLDS |
| tier default | range | 200 | 6287.0 | 27163.5 | 4.32 | 1.000 | scan | 379.0 | HOLDS |
| tier default | clustered | 50 | 2155.6 | 6864.9 | 3.18 | 0.975 | scan | 407.1 | HOLDS |
| tier default | clustered | 100 | 3661.9 | 13596.4 | 3.71 | 1.000 | scan | 407.1 | HOLDS |
| tier default | clustered | 200 | 6287.0 | 27342.5 | 4.35 | 0.970 | scan | 407.1 | HOLDS |
| tier cap 1 | random | 50 | 411.7 | 2228.0 | 5.41 | 0.415 | walk | n/a | FAILS |
| tier cap 1 | random | 100 | 717.1 | 2589.5 | 3.61 | 1.000 | scan | 415.2 | HOLDS |
| tier cap 1 | random | 200 | 1277.5 | 4841.8 | 3.79 | 1.000 | scan | 415.2 | HOLDS |
| tier cap 1 | range | 50 | 411.7 | 2572.0 | 6.25 | 0.615 | scan | 379.0 | HOLDS |
| tier cap 1 | range | 100 | 717.1 | 2569.8 | 3.58 | 1.000 | scan | 379.0 | HOLDS |
| tier cap 1 | range | 200 | 1277.5 | 4797.5 | 3.76 | 1.000 | scan | 379.0 | HOLDS |
| tier cap 1 | clustered | 50 | 411.7 | 2626.2 | 6.38 | 0.655 | scan | 407.1 | HOLDS |
| tier cap 1 | clustered | 100 | 717.1 | 2619.7 | 3.65 | 0.850 | scan | 407.1 | HOLDS |
| tier cap 1 | clustered | 200 | 1277.5 | 4863.0 | 3.81 | 0.850 | scan | 407.1 | HOLDS |

Break-even (A* = unfiltered graph p50 divided by the flat exact p50 per id; s* = A* / n), computed from the rows:

- flat exact unfiltered p50 17438.4 us over n = 100000: 174.4 ns per id; the build-cost note's break-even for this dataset: about 4900 ids, s* about 0.049

| arm | ef | unfiltered p50 us | A* ids | s* |
|---|---|---|---|---|
| graph (live) | 50 | 433.8 | 2488 | 0.0249 |
| graph (live) | 100 | 764.2 | 4383 | 0.0438 |
| graph (live) | 200 | 1368.6 | 7848 | 0.0785 |
| graph (sealed) | 50 | 407.5 | 2337 | 0.0234 |
| graph (sealed) | 100 | 715.4 | 4103 | 0.0410 |
| graph (sealed) | 200 | 1285.3 | 7371 | 0.0737 |
| tier default | 50 | 2155.6 | 12361 | 0.1236 |
| tier default | 100 | 3661.9 | 20999 | 0.2100 |
| tier default | 200 | 6287.0 | 36053 | 0.3605 |
| tier cap 1 | 50 | 411.7 | 2361 | 0.0236 |
| tier cap 1 | 100 | 717.1 | 4112 | 0.0411 |
| tier cap 1 | 200 | 1277.5 | 7326 | 0.0733 |

### T29 the engine's thresholds: DESCRIPTIVE (no bar)

Rule: T29 the engine's thresholds. The engine plans a direct scoring of the allow-list at or below selectivity 0.2 (0.05 on the PQ path) and otherwise walks with a bits filter (`LSMVectorIndex.preFilterPlan`, `GlobalConfiguration` 1453 to 1488; the 0.05 sits below a measured crossover of 6 to 7 percent on a 20,000-vector 128-d index). The report gives, per pattern and s, the arm and ef with the lowest p50 among valid rows with recall10 at least 0.95, whether that path is a scan or a walk, the largest s at which a scan is best and the smallest s above it where a walk is best, and sets them beside 0.2 and 0.05. Descriptive, no bar.

| pattern | s | best arm (valid, recall10 at least 0.95) | ef or nprobe | recall10 | p50 us | class | runner-up (other arm, p50 us) | within 1.3x |
|---|---|---|---|---|---|---|---|---|
| random | 0.5 | graph (sealed) | 50 | 0.9797 | 708.9 | walk | tier cap 1, 713.4 | yes |
| random | 0.1 | graph (sealed) | 50 | 0.9867 | 2024.5 | walk | tier cap 1, 2030.1 | yes |
| random | 0.01 | flat exact | 0 | 1.0000 | 415.2 | scan | graph (sealed), 2578.6 | no |
| random | 0.001 | flat exact | 0 | 1.0000 | 303.6 | scan | graph (sealed), 2348.9 | no |
| range | 0.5 | tier cap 1 | 50 | 0.9778 | 710.0 | walk | graph (sealed), 715.5 | yes |
| range | 0.1 | flat exact | 0 | 1.0000 | 1775.3 | scan | tier cap 1, 2024.4 | yes |
| range | 0.01 | flat exact | 0 | 1.0000 | 379.0 | scan | graph (sealed), 2504.7 | no |
| range | 0.001 | flat exact | 0 | 1.0000 | 256.7 | scan | graph (sealed), 2336.8 | no |
| clustered | 0.5 | tier cap 1 | 50 | 0.9766 | 675.4 | walk | graph (sealed), 680.7 | yes |
| clustered | 0.1 | flat exact | 0 | 1.0000 | 3394.5 | scan | tier default, 6134.4 | no |
| clustered | 0.01 | flat exact | 0 | 1.0000 | 407.1 | scan | graph (sealed), 2598.0 | no |
| clustered | 0.001 | flat exact | 0 | 1.0000 | 339.4 | scan | graph (sealed), 2344.1 | no |

Per pattern, the classes of the best path (the engine plans a direct scoring of the allow-list at or below s = 0.2, and at or below 0.05 on the PQ path):

- random: best path is a scan at s in [0.001, 0.01], a graph walk at s in [0.1, 0.5], an IVF probe at s in none; largest s with a scan best 0.01, smallest s above it with a walk best 0.1
- range: best path is a scan at s in [0.001, 0.01, 0.1], a graph walk at s in [0.5], an IVF probe at s in none; largest s with a scan best 0.1, smallest s above it with a walk best 0.5
- clustered: best path is a scan at s in [0.001, 0.01, 0.1], a graph walk at s in [0.5], an IVF probe at s in none; largest s with a scan best 0.1, smallest s above it with a walk best 0.5

The rule names two classes (scan, walk). The IVF arm is a list probe and is its own class here (probe): where it is the best arm the cell is neither a scan nor a walk, so it is left out of the largest-s-with-a-scan and smallest-s-with-a-walk statements above. The harness report counted a probe cell as a walk; that difference is not scored.

Cells where the best path and the runner-up are within 1.3 times (a claim in either direction needs repeats, DECISIONS #240):

- random s=0.5: graph (sealed) 708.9 us against tier cap 1 713.4 us
- random s=0.1: graph (sealed) 2024.5 us against tier cap 1 2030.1 us
- range s=0.5: tier cap 1 710.0 us against graph (sealed) 715.5 us
- range s=0.1: flat exact 1775.3 us against tier cap 1 2024.4 us
- clustered s=0.5: tier cap 1 675.4 us against graph (sealed) 680.7 us

### Cross-check against the harness's own report

- verdict words of `logs/filter-dbpedia768-report.md` against this script: T26 harness HOLDS / here HOLDS; T27 harness FAILS / here FAILS; T28 harness FAILS / here FAILS; VOID rows harness 0 / here 0
- T27 cells (arm x pattern x ef): harness table 24, here 24, cells with a different verdict 0
- T28 cells (arm x pattern x ef): harness table 36, here 36, cells with a different verdict 0
- cross-check result: agrees on every item above

T27 failing cells, dbpedia768:

| arm | pattern | ef | s | unfiltered recall10 | filtered recall10 | drop |
|---|---|---|---|---|---|---|
| graph (live) | clustered | 50 | 0.1 | 0.9598 | 0.9273 | +0.0325 |
| graph (live) | clustered | 100 | 0.1 | 0.9841 | 0.9445 | +0.0396 |
| graph (sealed) | clustered | 50 | 0.1 | 0.9598 | 0.9273 | +0.0325 |
| graph (sealed) | clustered | 100 | 0.1 | 0.9841 | 0.9445 | +0.0396 |
| tier default | clustered | 50 | 0.1 | 0.9870 | 0.9630 | +0.0240 |
| tier cap 1 | clustered | 50 | 0.1 | 0.9611 | 0.9245 | +0.0366 |
| tier cap 1 | clustered | 100 | 0.1 | 0.9840 | 0.9432 | +0.0408 |

T28 failing cells, dbpedia768 (ratio above 3.0 and `fallback_any_share` below 0.5):

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | `fallback_any_share` |
|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 433.8 | 2382.6 | 5.49 | 0.440 |
| graph (sealed) | random | 50 | 407.5 | 2247.0 | 5.51 | 0.440 |
| tier cap 1 | random | 50 | 411.7 | 2228.0 | 5.41 | 0.415 |

## Verdicts

| dataset | T26 | T27 | T28 | T29 | T27 failing cells | T28 failing cells | VOID rows |
|---|---|---|---|---|---|---|---|
| sift128 | HOLDS | HOLDS | FAILS | descriptive | 0 | 1 | 0 |
| dbpedia768 | HOLDS | FAILS | FAILS | descriptive | 7 | 3 | 0 |

Rule (repetition): Repetition. n=1 per cell, one draw of each allow set. A claim of 1.3 times or more between two paths needs repeats (DECISIONS #240: at least 2 times, 3 runs per arm; 1.3 to 2 times, 5 or more; below 1.3 times, 10 or more); the report lists the cells where the best path and the runner-up are within 1.3 times.
