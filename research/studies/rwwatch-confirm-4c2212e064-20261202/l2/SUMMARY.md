# rwwatch-confirm-4c2212e064-20261202: results

Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).

## Verdicts (rules fixed before the run)

- vector search warm p50: NOT RUN
- SQL filter count (scan) warm p50: NOT RUN
- lsqbq4q7 q7 view median: NOT DECIDED (the q7 view median is neither a REGRESSION nor below 1.05 with enough pairs) [l-rep: 1.115 [0.987, 1.192] n=10 FLAT] [l-aa: 0.956 [0.913, 1.074] n=11 FLAT] [l-j25: 1.025 [0.917, 1.279] n=11 FLAT] [l-range: 1.000 [0.948, 1.155] n=10 FLAT]

| stage | B side / A side | early (the sweep window) | after the warm-up |
|---|---|---|---|

## l-aa jdk21: A2 `0f3bb2238c` against A `0f3bb2238c`

Rounds with both arms: 14 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 1.024 [0.989, 1.131] n=11 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms')` | 1.012 [0.944, 1.066] n=11 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms')` | 0.956 [0.913, 1.074] n=11 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms')` | 1.000 [0.924, 1.048] n=11 FLAT |

## l-rep jdk21: B `4c2212e064` against A `0f3bb2238c`

Rounds with both arms: 18 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 1.070 [0.948, 1.132] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms')` | 1.036 [0.989, 1.148] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms')` | 1.115 [0.987, 1.192] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms')` | 1.047 [1.000, 1.153] n=10 FLAT |

## l-j25 jdk25: B `4c2212e064` against A `0f3bb2238c`

Rounds with both arms: 14 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 1.124 [0.876, 1.212] n=11 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms')` | 1.066 [0.927, 1.160] n=11 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms')` | 1.025 [0.917, 1.279] n=11 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms')` | 1.129 [0.954, 1.203] n=11 FLAT |

## l-range jdk21: B `4c2212e064` against P `1527488fb5`

Rounds with both arms: 12 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 0.989 [0.940, 1.092] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms')` | 0.979 [0.924, 1.098] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms')` | 1.000 [0.948, 1.155] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms')` | 0.978 [0.941, 1.000] n=10 FLAT |
