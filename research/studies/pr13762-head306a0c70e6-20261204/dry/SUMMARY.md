# pr13762-head306a0c70e6-20261204: results

Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).

## aa-j25 jdk25: mainZ `cc06931563` against main `cc06931563`

Rounds with both arms: 3 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |

## hvm-j25 jdk25: head `306a0c70e6` against main `cc06931563`

Rounds with both arms: 3 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT cypher-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |
| `('RESULT cypher-rows median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |
| `('RESULT cypher-sum median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |
| `('RESULT sql-count median <N> us per query, rows <N> last value <N> #0', 0, 'us')` | no ratio (n=0) WEAK |
