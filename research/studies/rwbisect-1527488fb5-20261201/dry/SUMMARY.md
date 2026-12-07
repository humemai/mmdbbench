# rwbisect-1527488fb5-20261201: results

Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).

## minmaxsql-warm jdk25: B `1527488fb5` against A `0f3bb2238c`

Rounds with both arms: 4 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT Cypher ORDER BY LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT Cypher count WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT Cypher max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT Cypher max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT count(*) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT count(*) WHERE a BETWEEN <N> AND <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 1, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | no ratio (n=0) WEAK |

## cypherpointlookupparams-warm jdk25: B `1527488fb5` against A `0f3bb2238c`

Rounds with both arms: 4 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('Cypher, $id parameter', 0, 'ms')` | no ratio (n=0) WEAK |
| `('Cypher, embedded literal', 0, 'ms')` | no ratio (n=0) WEAK |
| `('SQL, :id parameter', 0, 'ms')` | no ratio (n=0) WEAK |
| `('SQL, embedded literal', 0, 'ms')` | no ratio (n=0) WEAK |

## watch-vector-hier jdk25: B `1527488fb5` against Bflat `1527488fb5` -Dwatch.addHierarchy=false

Rounds with both arms: 4 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT vector index build <N> ms #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT vector search top-<N> p<N> <N> ms #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT vector search top-<N> total of <N> <N> ms #0', 0, 'ms')` | no ratio (n=0) WEAK |

## traversecost-residual jdk25: B `1527488fb5` against m11503 `8964e4f3ce`

Rounds with both arms: 4 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms')` | no ratio (n=0) WEAK |
| `('RESULT SQL MATCH while, no where p<N> <N> ms differs <N>x (e.g. got <N> want <N>) #0', 0, 'ms')` | no ratio (n=0) WEAK |
