# Scan 4971f09ce2..195354fd74 (regression-scan-888b-4971-20261102, out scan2)

Reference 4971f09ce2; step rule: first in-range SHA more than 5 % away from the reference that stays away through 195354fd74 (see the docstring of score_scan.py). Ratios are SHA / 4971f09ce2 on the per-SHA median over clean rounds (above 1 = slower).

## minmaxsql JDK 25

clean rounds per SHA: 4971f09ce2 5, 195354fd74 5

| figure | 4971f09ce2 | 195354fd74 | step (worse) | step (better) |
|---|---|---|---|---|
| | pos 126 | pos 176 | | |
| **Cypher count WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 0.960 | - | - |
| **count(*) WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 1.025 | - | - |
| **index API entries p50** * | 1.000 ref | 1.008 | - | - |
| **index API first key p50** * | 1.000 ref | 0.944 | - | 195354fd74 (after 4971f09ce2, overlap) |
| **max(a) index pN N ms N check N ok** * | 1.000 ref | 1.725 | 195354fd74 (after 4971f09ce2, overlap) | - |
| Cypher ORDER BY LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.886 | - | 195354fd74 (after 4971f09ce2, overlap) |
| Cypher count WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.030 | - | - |
| Cypher max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.933 | - | 195354fd74 (after 4971f09ce2, overlap) |
| Cypher max(a) index pN N ms N check N ok | 1.000 ref | 1.064 | 195354fd74 (after 4971f09ce2, overlap) | - |
| Cypher min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.960 | - | - |
| Cypher min(a) index pN N ms N check N ok | 1.000 ref | 1.083 | 195354fd74 (after 4971f09ce2, overlap) | - |
| SQL ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.008 | - | - |
| SQL a ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.977 | - | - |
| count(*) WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.965 | - | - |
| count(*) WHERE a BETWEEN N AND N index pN N ms N check N ok | 1.000 ref | 0.844 | - | 195354fd74 (after 4971f09ce2, overlap) |
| max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.030 | - | - |
| min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.985 | - | - |
| min(a) index pN N ms N check N ok | 1.000 ref | 1.000 | - | - |

(* = figure named in the sweep SUMMARY; bold rows first.)

### minmaxsql JDK 25: Cypher count WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 5 | 0.101 | 1.000 | 0.097..0.102 |
| 195354fd74 | 176 | 5 | 0.097 | 0.960 | 0.095..0.103 |

### minmaxsql JDK 25: count(*) WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 5 | 0.564 | 1.000 | 0.528..0.768 |
| 195354fd74 | 176 | 5 | 0.578 | 1.025 | 0.558..1.018 |

### minmaxsql JDK 25: index API entries p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 5 | 12.08 | 1.000 | 11.53..12.21 |
| 195354fd74 | 176 | 5 | 12.18 | 1.008 | 12.07..12.59 |

### minmaxsql JDK 25: index API first key p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 5 | 0.072 | 1.000 | 0.061..0.098 |
| 195354fd74 | 176 | 5 | 0.068 | 0.944 | 0.059..0.129 | <- step (better)

### minmaxsql JDK 25: max(a) index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 5 | 0.178 | 1.000 | 0.153..0.307 |
| 195354fd74 | 176 | 5 | 0.307 | 1.725 | 0.151..0.422 | <- step (worse)

## minmaxsql JDK 21

clean rounds per SHA: 4971f09ce2 4, 195354fd74 5

dropped runs: noisy 1

| figure | 4971f09ce2 | 195354fd74 | step (worse) | step (better) |
|---|---|---|---|---|
| | pos 126 | pos 176 | | |
| **Cypher count WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 1.026 | - | - |
| **count(*) WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 1.477 | 195354fd74 (after 4971f09ce2, clear) | - |
| **index API entries p50** * | 1.000 ref | 1.030 | - | - |
| **index API first key p50** * | 1.000 ref | 1.159 | 195354fd74 (after 4971f09ce2, overlap) | - |
| **max(a) index pN N ms N check N ok** * | 1.000 ref | 1.449 | 195354fd74 (after 4971f09ce2, overlap) | - |
| Cypher ORDER BY LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.870 | - | 195354fd74 (after 4971f09ce2, overlap) |
| Cypher count WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.883 | - | 195354fd74 (after 4971f09ce2, overlap) |
| Cypher max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.982 | - | - |
| Cypher max(a) index pN N ms N check N ok | 1.000 ref | 0.980 | - | - |
| Cypher min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.011 | - | - |
| Cypher min(a) index pN N ms N check N ok | 1.000 ref | 1.010 | - | - |
| SQL ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.006 | - | - |
| SQL a ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.964 | - | - |
| count(*) WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.110 | 195354fd74 (after 4971f09ce2, overlap) | - |
| count(*) WHERE a BETWEEN N AND N index pN N ms N check N ok | 1.000 ref | 0.963 | - | - |
| max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.000 | - | - |
| min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.921 | - | 195354fd74 (after 4971f09ce2, overlap) |
| min(a) index pN N ms N check N ok | 1.000 ref | 1.014 | - | - |

(* = figure named in the sweep SUMMARY; bold rows first.)

### minmaxsql JDK 21: Cypher count WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 4 | 0.0975 | 1.000 | 0.095..0.103 |
| 195354fd74 | 176 | 5 | 0.1 | 1.026 | 0.099..0.108 |

### minmaxsql JDK 21: count(*) WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 4 | 0.5485 | 1.000 | 0.527..0.562 |
| 195354fd74 | 176 | 5 | 0.81 | 1.477 | 0.751..0.938 | <- step (worse)

### minmaxsql JDK 21: index API entries p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 4 | 12 | 1.000 | 11.9..12.2 |
| 195354fd74 | 176 | 5 | 12.37 | 1.030 | 11.88..12.61 |

### minmaxsql JDK 21: index API first key p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 4 | 0.069 | 1.000 | 0.064..0.113 |
| 195354fd74 | 176 | 5 | 0.08 | 1.159 | 0.073..0.087 | <- step (worse)

### minmaxsql JDK 21: max(a) index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 4 | 0.2595 | 1.000 | 0.158..0.325 |
| 195354fd74 | 176 | 5 | 0.376 | 1.449 | 0.149..0.413 | <- step (worse)

## Steps of the focus figures

- minmaxsql jdk25: Cypher count WHERE a = N index pN N ms N check N ok: no persistent move of more than 5 % inside the range
- minmaxsql jdk25: count(*) WHERE a = N index pN N ms N check N ok: no persistent move of more than 5 % inside the range
- minmaxsql jdk25: index API entries p50: no persistent move of more than 5 % inside the range
- minmaxsql jdk25: index API first key p50: better step at 195354fd74 (overlap); the commits are `git log --oneline 4971f09ce2..195354fd74`
- minmaxsql jdk25: max(a) index pN N ms N check N ok: worse step at 195354fd74 (overlap); the commits are `git log --oneline 4971f09ce2..195354fd74`
- minmaxsql jdk21: Cypher count WHERE a = N index pN N ms N check N ok: no persistent move of more than 5 % inside the range
- minmaxsql jdk21: count(*) WHERE a = N index pN N ms N check N ok: worse step at 195354fd74 (clear); the commits are `git log --oneline 4971f09ce2..195354fd74`
- minmaxsql jdk21: index API entries p50: no persistent move of more than 5 % inside the range
- minmaxsql jdk21: index API first key p50: worse step at 195354fd74 (overlap); the commits are `git log --oneline 4971f09ce2..195354fd74`
- minmaxsql jdk21: max(a) index pN N ms N check N ok: worse step at 195354fd74 (overlap); the commits are `git log --oneline 4971f09ce2..195354fd74`
