# rwbisect-1527488fb5-20261201: results

Each stage is one pair; ratio = test / ref on lower-is-better figures (above 1 = test slower), with ab.py's 95% interval and the number of clean pairs. Classes as the sweep's score.py (REGRESSION needs >= 10 clean pairs, CI lower bound above 1 and ratio >= 1.05).

## minmaxsql-warm jdk25: B `1527488fb5` against A `0f3bb2238c`

Rounds with both arms: 13 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT Cypher ORDER BY LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.910 [0.820, 1.000] n=12 FLAT |
| `('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.514 [1.452, 1.593] n=12 REGRESSION |
| `('RESULT Cypher count WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.925 [0.660, 1.223] n=12 FLAT |
| `('RESULT Cypher max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.222 [1.087, 1.393] n=12 REGRESSION |
| `('RESULT Cypher max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.000 [1.000, 1.143] n=12 FLAT |
| `('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.377 [0.851, 1.701] n=12 FLAT |
| `('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.000 [1.000, 1.143] n=12 FLAT |
| `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.324 [1.265, 1.391] n=12 REGRESSION |
| `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.339 [1.296, 1.404] n=12 REGRESSION |
| `('RESULT count(*) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.973 [0.951, 0.987] n=12 FLAT |
| `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.533 [0.479, 0.569] n=12 IMPROVED |
| `('RESULT count(*) WHERE a BETWEEN <N> AND <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.021 [1.007, 1.045] n=12 FLAT |
| `('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 0, 'ms')` | 1.024 [0.999, 1.056] n=12 FLAT |
| `('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 1, 'ms')` | 0.917 [0.850, 0.944] n=12 IMPROVED |
| `('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.282 [1.254, 1.319] n=12 REGRESSION |
| `('RESULT max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.632 [0.571, 0.718] n=12 IMPROVED |
| `('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 1.821 [1.541, 1.905] n=12 REGRESSION |
| `('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 0.550 [0.403, 0.677] n=12 IMPROVED |

## cypherpointlookupparams-warm jdk25: B `1527488fb5` against A `0f3bb2238c`

Rounds with both arms: 13 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('Cypher, $id parameter', 0, 'ms')` | 0.940 [0.802, 1.078] n=12 FLAT |
| `('Cypher, embedded literal', 0, 'ms')` | 0.971 [0.828, 1.081] n=12 FLAT |
| `('SQL, :id parameter', 0, 'ms')` | 1.027 [0.944, 1.070] n=12 FLAT |
| `('SQL, embedded literal', 0, 'ms')` | 1.111 [0.934, 1.280] n=12 FLAT |

## watch-vector-hier jdk25: B `1527488fb5` against Bflat `1527488fb5` -Dwatch.addHierarchy=false

Rounds with both arms: 13 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT vector index build <N> ms #0', 0, 'ms')` | 1.078 [1.068, 1.082] n=12 REGRESSION |
| `('RESULT vector search top-<N> p<N> <N> ms #0', 0, 'ms')` | 1.035 [0.984, 1.121] n=12 FLAT |
| `('RESULT vector search top-<N> total of <N> <N> ms #0', 0, 'ms')` | 1.124 [0.900, 1.269] n=12 FLAT |

## traversecost-residual jdk25: B `1527488fb5` against m11503 `8964e4f3ce`

Rounds with both arms: 13 (round 0 is dropped by ab.py). Answers: identical between the arms on every answer-bearing line


| figure | ratio [95% CI] n class |
|---|---|
| `('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms')` | 1.017 [0.978, 1.159] n=10 FLAT |
| `('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 1.053 [1.038, 1.087] n=10 REGRESSION |
| `('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 1.066 [1.055, 1.117] n=10 REGRESSION |
| `('RESULT SQL MATCH while, no where p<N> <N> ms differs <N>x (e.g. got <N> want <N>) #0', 0, 'ms')` | 1.057 [1.042, 1.072] n=10 REGRESSION |
