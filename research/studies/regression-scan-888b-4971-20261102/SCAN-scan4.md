# Scan e5040d0339..195354fd74 (regression-scan-888b-4971-20261102, out scan4)

Reference e5040d0339; step rule: first in-range SHA more than 5 % away from the reference that stays away through 195354fd74 (see the docstring of score_scan.py). Ratios are SHA / e5040d0339 on the per-SHA median over clean rounds (above 1 = slower).

## cypherindexedcount JDK 25

clean rounds per SHA: e5040d0339 6, 4971f09ce2 6, bc35db341d 6, f9d9942762 6, d955107174 6, 195354fd74 6

| figure | e5040d0339 | 4971f09ce2 | bc35db341d | f9d9942762 | d955107174 | 195354fd74 | step (worse) | step (better) |
|---|---|---|---|---|---|---|---|---|
| | pos - | pos 126 | pos 167 | pos 171 | pos 172 | pos 176 | | |
| **cypher count a = $p median N us per call (min N max N) answer N** * | 1.000 ref | 0.898 | 0.919 | 0.888 | 0.871 | 0.892 | - | 4971f09ce2 (after e5040d0339, overlap) |
| **cypher count a = N median N us per call (min N max N) answer N** * | 1.000 ref | 0.953 | 0.915 | 0.957 | 0.960 | 0.917 | - | 195354fd74 (after d955107174, overlap) |
| **sql count a = N median N us per call (min N max N) answer N** * | 1.000 ref | 0.946 | 0.960 | 0.942 | 0.943 | 0.931 | - | f9d9942762 (after bc35db341d, overlap) |
| cypher count a < N median N us per call (min N max N) answer N | 1.000 ref | 0.945 | 0.957 | 0.959 | 0.970 | 0.970 | - | - |
| cypher rows a = N median N us per call (min N max N) answer N | 1.000 ref | 0.939 | 0.930 | 0.976 | 0.886 | 1.068 | 195354fd74 (after d955107174, overlap) | - |

(* = figure named in the sweep SUMMARY; bold rows first.)

### cypherindexedcount JDK 25: cypher count a = $p median N us per call (min N max N) answer N

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| e5040d0339 | - | 6 | 0.01079 | 1.000 | 0.00963..0.01213 |
| 4971f09ce2 | 126 | 6 | 0.009685 | 0.898 | 0.00877..0.01042 | <- step (better)
| bc35db341d | 167 | 6 | 0.009915 | 0.919 | 0.00902..0.0109 |
| f9d9942762 | 171 | 6 | 0.009585 | 0.888 | 0.00922..0.01086 |
| d955107174 | 172 | 6 | 0.009395 | 0.871 | 0.00867..0.00977 |
| 195354fd74 | 176 | 6 | 0.00963 | 0.892 | 0.00886..0.01039 |

### cypherindexedcount JDK 25: cypher count a = N median N us per call (min N max N) answer N

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| e5040d0339 | - | 6 | 0.01448 | 1.000 | 0.01385..0.01572 |
| 4971f09ce2 | 126 | 6 | 0.0138 | 0.953 | 0.01236..0.01413 |
| bc35db341d | 167 | 6 | 0.01325 | 0.915 | 0.01214..0.01432 |
| f9d9942762 | 171 | 6 | 0.01386 | 0.957 | 0.01316..0.01428 |
| d955107174 | 172 | 6 | 0.01391 | 0.960 | 0.01254..0.01473 |
| 195354fd74 | 176 | 6 | 0.01328 | 0.917 | 0.01261..0.01394 | <- step (better)

### cypherindexedcount JDK 25: sql count a = N median N us per call (min N max N) answer N

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| e5040d0339 | - | 6 | 0.03402 | 1.000 | 0.03301..0.04048 |
| 4971f09ce2 | 126 | 6 | 0.03219 | 0.946 | 0.03056..0.03304 |
| bc35db341d | 167 | 6 | 0.03266 | 0.960 | 0.03153..0.03486 |
| f9d9942762 | 171 | 6 | 0.03204 | 0.942 | 0.03095..0.0338 | <- step (better)
| d955107174 | 172 | 6 | 0.03209 | 0.943 | 0.03087..0.03317 |
| 195354fd74 | 176 | 6 | 0.03167 | 0.931 | 0.0309..0.03433 |

## cypherindexedcount JDK 21

clean rounds per SHA: e5040d0339 6, 4971f09ce2 6, bc35db341d 6, f9d9942762 6, d955107174 6, 195354fd74 6

| figure | e5040d0339 | 4971f09ce2 | bc35db341d | f9d9942762 | d955107174 | 195354fd74 | step (worse) | step (better) |
|---|---|---|---|---|---|---|---|---|
| | pos - | pos 126 | pos 167 | pos 171 | pos 172 | pos 176 | | |
| **cypher count a = $p median N us per call (min N max N) answer N** * | 1.000 ref | 0.888 | 0.876 | 0.922 | 0.884 | 0.920 | - | 4971f09ce2 (after e5040d0339, overlap) |
| **cypher count a = N median N us per call (min N max N) answer N** * | 1.000 ref | 0.973 | 0.915 | 0.915 | 0.968 | 0.989 | - | - |
| **sql count a = N median N us per call (min N max N) answer N** * | 1.000 ref | 1.025 | 1.009 | 0.993 | 1.020 | 0.996 | - | - |
| cypher count a < N median N us per call (min N max N) answer N | 1.000 ref | 0.998 | 0.996 | 0.997 | 0.990 | 1.000 | - | - |
| cypher rows a = N median N us per call (min N max N) answer N | 1.000 ref | 0.950 | 0.930 | 0.894 | 0.946 | 0.956 | - | - |

(* = figure named in the sweep SUMMARY; bold rows first.)

### cypherindexedcount JDK 21: cypher count a = $p median N us per call (min N max N) answer N

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| e5040d0339 | - | 6 | 0.01157 | 1.000 | 0.01042..0.01285 |
| 4971f09ce2 | 126 | 6 | 0.01028 | 0.888 | 0.00987..0.01121 | <- step (better)
| bc35db341d | 167 | 6 | 0.01013 | 0.876 | 0.00958..0.01041 |
| f9d9942762 | 171 | 6 | 0.01067 | 0.922 | 0.01028..0.01093 |
| d955107174 | 172 | 6 | 0.01023 | 0.884 | 0.00976..0.01144 |
| 195354fd74 | 176 | 6 | 0.01064 | 0.920 | 0.01039..0.01107 |

### cypherindexedcount JDK 21: cypher count a = N median N us per call (min N max N) answer N

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| e5040d0339 | - | 6 | 0.01473 | 1.000 | 0.01386..0.01507 |
| 4971f09ce2 | 126 | 6 | 0.01432 | 0.973 | 0.01293..0.01494 |
| bc35db341d | 167 | 6 | 0.01347 | 0.915 | 0.01311..0.0151 |
| f9d9942762 | 171 | 6 | 0.01347 | 0.915 | 0.01207..0.01456 |
| d955107174 | 172 | 6 | 0.01425 | 0.968 | 0.01371..0.01548 |
| 195354fd74 | 176 | 6 | 0.01456 | 0.989 | 0.01229..0.01501 |

### cypherindexedcount JDK 21: sql count a = N median N us per call (min N max N) answer N

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| e5040d0339 | - | 6 | 0.03687 | 1.000 | 0.03389..0.03894 |
| 4971f09ce2 | 126 | 6 | 0.0378 | 1.025 | 0.03529..0.03973 |
| bc35db341d | 167 | 6 | 0.03719 | 1.009 | 0.03451..0.0397 |
| f9d9942762 | 171 | 6 | 0.0366 | 0.993 | 0.03435..0.03828 |
| d955107174 | 172 | 6 | 0.03762 | 1.020 | 0.03465..0.04299 |
| 195354fd74 | 176 | 6 | 0.03671 | 0.996 | 0.03536..0.03829 |

## Steps of the focus figures

- cypherindexedcount jdk25: cypher count a = $p median N us per call (min N max N) answer N: better step at 4971f09ce2 (overlap); the commits are `git log --oneline e5040d0339..4971f09ce2`
- cypherindexedcount jdk25: cypher count a = N median N us per call (min N max N) answer N: better step at 195354fd74 (overlap); the commits are `git log --oneline d955107174..195354fd74`
- cypherindexedcount jdk25: sql count a = N median N us per call (min N max N) answer N: better step at f9d9942762 (overlap); the commits are `git log --oneline bc35db341d..f9d9942762`
- cypherindexedcount jdk21: cypher count a = $p median N us per call (min N max N) answer N: better step at 4971f09ce2 (overlap); the commits are `git log --oneline e5040d0339..4971f09ce2`
- cypherindexedcount jdk21: cypher count a = N median N us per call (min N max N) answer N: no persistent move of more than 5 % inside the range
- cypherindexedcount jdk21: sql count a = N median N us per call (min N max N) answer N: no persistent move of more than 5 % inside the range
