# Warmed openCypher min with a range predicate: 26.11.1 against 7b587f73bf, and PR #13762

A = 26.11.1 `0f3bb2238c`. B = sweep head `7b587f73bf`. base = `185333f068`. PR = `99587e8213` (on base). Laptop, cores 6 and 7, `-Xmx2g`, one timed run at a time, round 0 discarded, up to 11 pairs. Ratios are the median paired ratio with its 95% interval (`tools/ab.py`); above 1 means slower. Fewer than 10 clean pairs is marked.

## Verdict

1. **Real as a warm-up difference, not as a lasting per-call cost.** In the early window after SQL queries in the same JVM, B/A is 1.181 to 1.462 and base/A 1.228 to 1.334 on JDK 21 and 25. By batches 270-299 (after SQL, and alone) base/A is 0.987 to 1.044 and B/A 1.016 to 1.105. The highest of those B/A values is JDK 21 alone, 1.105 [1.001, 1.207], where base/A is 0.987 [0.981, 1.045].
2. **Not the cause of #13761.** The query is answered by `MIN FROM INDEX`, `PhysicalOrderRidFetcher.start` never runs for it, and the gap is already there before #11880.
3. **The PR head does not remove it.** In the early windows PR/A stays 1.189 to 1.429; PR/base over all rows is 0.912 to 1.102.

Nothing here to report upstream or to add to the #13762 timing comment.

## Timings

| `min(v.a) WHERE v.a > 100000`: program, window | JDK | A ms | B ms | PR ms | B/A | PR/A | base/A | PR/base |
|---|---|---|---|---|---|---|---|---|
| `SqlRangeSteady`, after SQL, batches 20-34 (the figure) | 21 | 0.00804 | 0.01014 | 0.01134 | 1.256 [1.215, 1.322] | 1.429 [1.213, 1.704] | 1.294 [1.259, 1.342] | 1.101 [0.942, 1.196] |
| `SqlRangeSteady`, after SQL, batches 20-34 (the figure) | 25 | 0.00751 | 0.00900 | 0.00930 | 1.181 [1.091, 1.367] | 1.231 [1.162, 1.369] (9 pairs) | 1.228 [1.160, 1.282] | 1.010 [0.941, 1.110] (9 pairs) |
| windows, after SQL, batches 20-34 | 21 | 0.00813 | 0.01097 | 0.01152 | 1.462 [1.159, 1.558] | 1.411 [1.219, 1.595] | 1.334 [1.123, 1.469] | 1.102 [0.962, 1.177] |
| windows, after SQL, batches 20-34 | 25 | 0.00760 | 0.00897 | 0.00914 | 1.241 [1.128, 1.446] | 1.189 [1.145, 1.304] (9 pairs) | 1.252 [1.213, 1.394] | 0.991 [0.937, 1.040] (9 pairs) |
| windows, after SQL, batches 100-129 | 21 | 0.00514 | 0.00635 | 0.00647 | 1.262 [1.135, 1.400] | 1.289 [1.127, 1.463] | 1.226 [1.093, 1.387] | 1.018 [0.905, 1.078] |
| windows, after SQL, batches 100-129 | 25 | 0.00471 | 0.00534 | 0.00521 | 1.077 [0.958, 1.326] | 1.209 [0.992, 1.316] (9 pairs) | 1.142 [0.975, 1.258] | 1.005 [0.885, 1.233] (9 pairs) |
| windows, after SQL, batches 270-299 | 21 | 0.00353 | 0.00359 | 0.00369 | 1.018 [0.992, 1.068] | 1.076 [1.025, 1.106] | 1.008 [0.994, 1.088] | 1.031 [0.991, 1.107] |
| windows, after SQL, batches 270-299 | 25 | 0.00321 | 0.00323 | 0.00340 | 1.016 [0.992, 1.061] | 1.085 [1.012, 1.714] (9 pairs) | 1.019 [0.993, 1.062] | 1.043 [1.020, 1.697] (9 pairs) |
| windows, query alone, batches 20-34 | 21 | 0.01443 | 0.01580 | 0.01724 | 1.070 [1.030, 1.148] | 1.123 [1.087, 1.239] | 1.148 [1.022, 1.176] | 1.015 [0.939, 1.186] |
| windows, query alone, batches 20-34 | 25 | 0.01467 | 0.01540 | 0.01692 | 1.052 [0.986, 1.145] | 1.152 [1.062, 1.213] | 1.098 [1.022, 1.182] | 0.988 [0.955, 1.086] |
| windows, query alone, batches 100-129 | 21 | 0.00773 | 0.00775 | 0.00776 | 0.980 [0.951, 1.055] | 0.991 [0.928, 1.154] | 1.023 [0.956, 1.160] | 0.912 [0.888, 1.068] |
| windows, query alone, batches 100-129 | 25 | 0.00653 | 0.00711 | 0.00668 | 1.126 [1.037, 1.202] | 1.068 [0.968, 1.104] | 1.122 [0.949, 1.359] | 0.978 [0.786, 1.064] |
| windows, query alone, batches 270-299 | 21 | 0.00350 | 0.00357 | 0.00355 | 1.105 [1.001, 1.207] | 1.047 [0.993, 1.159] | 0.987 [0.981, 1.045] | 1.019 [1.013, 1.070] |
| windows, query alone, batches 270-299 | 25 | 0.00304 | 0.00312 | 0.00323 | 1.023 [1.009, 1.045] | 1.072 [1.055, 1.088] | 1.044 [1.024, 1.569] | 1.035 [0.662, 1.061] |
| `CypherMinSteady`, query alone, batches 100-129 | 21 | 0.00739 | 0.00739 | 0.00750 | 0.976 [0.916, 1.114] | 1.009 [0.963, 1.075] | 0.998 [0.951, 1.036] | 1.009 [0.957, 1.105] |
| `CypherMinSteady`, query alone, batches 100-129 | 25 | 0.00662 | 0.00655 | 0.00632 | 1.025 [0.986, 1.077] | 0.970 [0.895, 1.073] | 1.038 [0.969, 1.168] | 0.962 [0.830, 0.996] |

"After SQL" means the JVM first ran an index API lookup and three SQL range queries, 35,000 calls each. A batch is 1,000 calls.

## Why it is not #13761

| build | plan of the min query | `PhysicalOrderRidFetcher.start` per 1,000 min queries | per 1,000 count queries (#13761 control) |
|---|---|---|---|
| rel `0f3bb2238c` | `MIN FROM INDEX V[a] WHERE v.a > 100000` | never (no event) | 1000 |
| parent `0e82385d13` | `MIN FROM INDEX V[a] WHERE v.a > 100000` | never (no event) | 1000 |
| merge `cbd7860f44` | `MIN FROM INDEX V[a] WHERE v.a > 100000` | never (no event) | 2000 |
| B `7b587f73bf` | `MIN FROM INDEX V[a] WHERE v.a > 100000` | never (no event) | 2000 |
| base `185333f068` | `MIN FROM INDEX V[a] WHERE v.a > 100000` | never (no event) | 2000 |
| pr `99587e8213` | `MIN FROM INDEX V[a] WHERE v.a > 100000` | never (no event) | 1000 |

Counts are JDK 25 method timing, not timings.

Gap before #11880 (`SqlRangeSteady`): JDK 21: parent of #11880 (`0e82385d13`) against A 1.251 [1.171, 1.418], #11880 merge (`cbd7860f44`) against its parent 1.068 [0.977, 1.152]; JDK 25: parent of #11880 (`0e82385d13`) against A 1.130 [1.004, 1.202], #11880 merge (`cbd7860f44`) against its parent 1.073 [0.968, 1.184].

## Other readings

- Bytes allocated per call (`CypherMinSteady`) are not higher on the newer builds. JDK 21: B/A 0.960 [0.945, 0.966], PR/base 1.003 [0.994, 1.022]; JDK 25: B/A 0.962 [0.956, 0.966], PR/base 1.009 [0.997, 1.026].
- The sweep's own lightly warmed figure (`MinMaxSql`, 1,000,000 vertices, 15 timed calls after 5) was B/A JDK 21 1.165 [1.046, 1.206], JDK 25 1.133 [1.060, 1.168].
- 480 timed runs have a meta file; 0 of them recorded thermal throttling.

## Not established

- Which commit between 26.11.1 and `0e82385d13` slows the warm-up. Not bisected (libraries for `77dc93d5b3` and `8964e4f3ce` exist in `~/build-scratch/tb-lib`).
- The mechanism. JIT warm-up that depends on what ran before is inferred from the windows; no compilation log or profile was taken.
- Whether the PR adds a small lasting cost on this path: PR/base at batches 270-299 is 1.019 to 1.043, PR/A 1.047 to 1.085. From reading the code only: `IndexMinMaxStep` builds a new `NodeIndexRangeScan` per execution, and the PR's `discardDecided()` on the sequential path calls `get()` on that new operator's `ThreadLocal` (`servedInParallel.set(false)`, there since #11880, does the like). Its cost was not measured on its own.
- Anything beyond 300,000 calls, the 1,000,000-vertex size, a server, concurrency, or another host.

## Files

Raw runs: `steady-jdk*`, `iso-jdk*`, `win-*`, `count/`, with `*.score-*.txt`. Sources in `src/` (run from `~/build-scratch/cymin-scripts`): `run.sh`, `run2.sh`, `CypherMinStarts.java`, `CypherMinSteady.java`, `CypherMinWindows.java`, `make_report.py`. `SqlRangeSteady.java`, `confirm.sh`, and `score_confirm.py` are those of `../regr-confirm-7b587f73bf-20261129/`, unchanged.
