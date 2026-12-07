# rwwatch-confirm-4c2212e064-20261202: results

Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).

## Verdicts (rules fixed before the run)

- vector search warm p50: DROPPED: the gap does not survive the warm-up
- SQL filter count (scan) warm p50: DROPPED: the gap does not survive the warm-up
- lsqbq4q7 jdk21 q7 view: NOT DECIDED (needs an A/A control before it can be a finding) (median 1.104 [1.028, 1.258] n=10 REGRESSION; min 1.069 [1.015, 1.096] n=10 REGRESSION)

| stage | B side / A side | early (the sweep window) | after the warm-up |
|---|---|---|---|
| v-total | B / A | 1.085 [1.047, 1.138] n=10 REGRESSION | 1.016 [0.983, 1.035] n=10 FLAT |
| s-total | B / A | 1.019 [0.992, 1.051] n=10 FLAT | 0.980 [0.960, 1.007] n=10 FLAT |

## v-total jdk25: B `4c2212e064` against A `0f3bb2238c`

Rounds with both arms: 16 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT vector index build <N> ms #0', 0, 'ms')` | 1.092 [1.070, 1.100] n=10 REGRESSION |
| `('RESULT vector search early p<N> <N> ms #0', 0, 'ms')` | 1.085 [1.047, 1.138] n=10 REGRESSION |
| `('RESULT vector search warm p<N> <N> ms #0', 0, 'ms')` | 1.016 [0.983, 1.035] n=10 FLAT |

## s-total jdk25: B `4c2212e064` against A `0f3bb2238c`

Rounds with both arms: 14 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT scan filter count early p<N> <N> ms #0', 0, 'ms')` | 1.019 [0.992, 1.051] n=10 FLAT |
| `('RESULT scan filter count warm p<N> <N> ms #0', 0, 'ms')` | 0.980 [0.960, 1.007] n=10 FLAT |

## l-total jdk21: B `4c2212e064` against A `0f3bb2238c`

Rounds with both arms: 16 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 0.994 [0.901, 1.080] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms')` | 0.948 [0.912, 1.037] n=10 FLAT |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms')` | 1.104 [1.028, 1.258] n=10 REGRESSION |
| `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms')` | 1.069 [1.015, 1.096] n=10 REGRESSION |
