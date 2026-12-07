# rwrange-bisect-20261201: results

Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).

## Long warm-up (w0, B / A)

| figure | early (executions 1,000 to 1,999) | after the warm-up |
|---|---|---|
| min(a) WHERE a > N | 1.385 [1.062, 1.409] n=11 REGRESSION | 0.870 [0.790, 0.945] n=11 IMPROVED |
| max(a) WHERE a < N | 0.927 [0.890, 0.997] n=11 IMPROVED | 0.836 [0.793, 0.988] n=11 IMPROVED |
| ORDER BY LIMIT, a AS c | 0.934 [0.753, 0.970] n=11 IMPROVED | 0.964 [0.854, 1.011] n=11 FLAT |
| ORDER BY LIMIT, a | 0.937 [0.882, 1.056] n=11 FLAT | 0.951 [0.906, 1.099] n=11 FLAT |
| Cypher max(a) WHERE a < N | 1.069 [1.006, 1.144] n=11 REGRESSION | 1.048 [1.015, 1.077] n=11 FLAT |
| Cypher min(a) WHERE a > N | 1.512 [1.242, 1.770] n=11 REGRESSION | 1.073 [1.009, 1.147] n=11 REGRESSION |
| no predicate: SQL min(a) | 0.632 [0.445, 0.842] n=11 IMPROVED | 0.779 [0.743, 0.846] n=11 IMPROVED |
| no predicate: SQL max(a) | 0.748 [0.703, 0.779] n=11 IMPROVED | 0.765 [0.612, 0.858] n=11 IMPROVED |
| no predicate: Cypher min(a) | 1.004 [0.969, 1.079] n=11 FLAT | 1.022 [0.953, 1.041] n=11 FLAT |
| no predicate: Cypher max(a) | 0.932 [0.835, 1.200] n=11 FLAT | 0.974 [0.846, 1.211] n=11 FLAT |

Verdict by the rule fixed before the run: the gap does NOT survive the warm-up: all 5 range statements are below 1.05 with 10 or more clean pairs. The bisect is not worth running.

## w0-longwarm jdk25: B `1527488fb5` against A `0f3bb2238c`

Rounds with both arms: 13 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT Cypher max(a) WHERE a < <N> index early p<N> <N> ms #0', 0, 'ms')` | 1.069 [1.006, 1.144] n=11 REGRESSION |
| `('RESULT Cypher max(a) WHERE a < <N> index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.048 [1.015, 1.077] n=11 FLAT |
| `('RESULT Cypher max(a) index early p<N> <N> ms #0', 0, 'ms')` | 0.932 [0.835, 1.200] n=11 FLAT |
| `('RESULT Cypher max(a) index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.974 [0.846, 1.211] n=11 FLAT |
| `('RESULT Cypher min(a) WHERE a > <N> index early p<N> <N> ms #0', 0, 'ms')` | 1.512 [1.242, 1.770] n=11 REGRESSION |
| `('RESULT Cypher min(a) WHERE a > <N> index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.073 [1.009, 1.147] n=11 REGRESSION |
| `('RESULT Cypher min(a) index early p<N> <N> ms #0', 0, 'ms')` | 1.004 [0.969, 1.079] n=11 FLAT |
| `('RESULT Cypher min(a) index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.022 [0.953, 1.041] n=11 FLAT |
| `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index early p<N> <N> ms #0', 0, 'ms')` | 0.934 [0.753, 0.970] n=11 IMPROVED |
| `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.964 [0.854, 1.011] n=11 FLAT |
| `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index early p<N> <N> ms #0', 0, 'ms')` | 0.937 [0.882, 1.056] n=11 FLAT |
| `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.951 [0.906, 1.099] n=11 FLAT |
| `('RESULT max(a) WHERE a < <N> index early p<N> <N> ms #0', 0, 'ms')` | 0.927 [0.890, 0.997] n=11 IMPROVED |
| `('RESULT max(a) WHERE a < <N> index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.836 [0.793, 0.988] n=11 IMPROVED |
| `('RESULT max(a) index early p<N> <N> ms #0', 0, 'ms')` | 0.748 [0.703, 0.779] n=11 IMPROVED |
| `('RESULT max(a) index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.765 [0.612, 0.858] n=11 IMPROVED |
| `('RESULT min(a) WHERE a > <N> index early p<N> <N> ms #0', 0, 'ms')` | 1.385 [1.062, 1.409] n=11 REGRESSION |
| `('RESULT min(a) WHERE a > <N> index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.870 [0.790, 0.945] n=11 IMPROVED |
| `('RESULT min(a) index early p<N> <N> ms #0', 0, 'ms')` | 0.632 [0.445, 0.842] n=11 IMPROVED |
| `('RESULT min(a) index warm p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.779 [0.743, 0.846] n=11 IMPROVED |
