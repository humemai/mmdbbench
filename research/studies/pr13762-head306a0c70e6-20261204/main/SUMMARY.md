# pr13762-head306a0c70e6-20261204: results

Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).

## aa-j25 jdk25: mainZ `cc06931563` against main `cc06931563`

Rounds with both arms: 10 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.995 [0.977, 1.024] n=9 WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.009 [0.972, 1.021] n=9 WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.015 [0.988, 1.038] n=9 WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.004 [0.974, 1.036] n=9 WEAK |

## hvm-j25 jdk25: head `306a0c70e6` against main `cc06931563`

Rounds with both arms: 10 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.706 [0.686, 0.717] n=8 WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.995 [0.989, 1.019] n=8 WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.725 [0.685, 0.742] n=8 WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.014 [0.996, 1.046] n=8 WEAK |

## hvb-j25 jdk25: head `306a0c70e6` against base0 `185333f068`

Rounds with both arms: 10 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.708 [0.679, 0.737] n=7 WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.011 [0.997, 1.034] n=7 WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.723 [0.697, 0.727] n=7 WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.032 [1.019, 1.048] n=7 WEAK |

## mvb-j25 jdk25: main `cc06931563` against base0 `185333f068`

Rounds with both arms: 12 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.015 [0.988, 1.030] n=7 WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.007 [1.005, 1.025] n=7 WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.000 [0.959, 1.021] n=7 WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.008 [0.997, 1.051] n=7 WEAK |

## aa-j21 jdk21: mainZ `cc06931563` against main `cc06931563`

Rounds with both arms: 12 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.986 [0.972, 1.028] n=8 WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.991 [0.986, 1.004] n=8 WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.966 [0.944, 1.003] n=8 WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.996 [0.978, 1.017] n=8 WEAK |

## hvm-j21 jdk21: head `306a0c70e6` against main `cc06931563`

Rounds with both arms: 12 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.683 [0.675, 0.698] n=8 WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.008 [1.001, 1.016] n=8 WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.682 [0.673, 0.710] n=8 WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.985 [0.968, 1.002] n=8 WEAK |

## hvb-j21 jdk21: head `306a0c70e6` against base0 `185333f068`

Rounds with both arms: 12 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.699 [0.689, 0.717] n=7 WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.040 [1.031, 1.045] n=7 WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 0.693 [0.684, 0.707] n=7 WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | 1.009 [0.996, 1.024] n=7 WEAK |
