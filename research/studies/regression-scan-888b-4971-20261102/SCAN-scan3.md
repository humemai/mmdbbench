# Scan 4971f09ce2..195354fd74 (regression-scan-888b-4971-20261102, out scan3)

Reference 4971f09ce2; step rule: first in-range SHA more than 5 % away from the reference that stays away through 195354fd74 (see the docstring of score_scan.py). Ratios are SHA / 4971f09ce2 on the per-SHA median over clean rounds (above 1 = slower).

## minmaxsql JDK 25

clean rounds per SHA: 4971f09ce2 6, bc35db341d 6, f9d9942762 6, d955107174 6, 195354fd74 5

dropped runs: noisy 1

| figure | 4971f09ce2 | bc35db341d | f9d9942762 | d955107174 | 195354fd74 | step (worse) | step (better) |
|---|---|---|---|---|---|---|---|
| | pos 126 | pos 167 | pos 171 | pos 172 | pos 176 | | |
| **Cypher count WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 1.014 | 0.952 | 0.947 | 0.971 | - | - |
| **count(*) WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 1.033 | 0.996 | 1.104 | 1.224 | d955107174 (after f9d9942762, overlap) | - |
| **index API entries p50** * | 1.000 ref | 1.012 | 1.033 | 1.012 | 1.013 | - | - |
| **index API first key p50** * | 1.000 ref | 0.941 | 0.881 | 0.941 | 0.966 | - | - |
| **max(a) index pN N ms N check N ok** * | 1.000 ref | 1.405 | 0.768 | 0.745 | 1.213 | 195354fd74 (after d955107174, overlap) | - |
| Cypher ORDER BY LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.940 | 0.863 | 0.918 | 0.868 | - | bc35db341d (after 4971f09ce2, overlap) |
| Cypher count WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.964 | 0.975 | 1.018 | 0.988 | - | - |
| Cypher max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.097 | 1.011 | 1.006 | 1.091 | 195354fd74 (after d955107174, overlap) | - |
| Cypher max(a) index pN N ms N check N ok | 1.000 ref | 0.970 | 0.990 | 0.980 | 0.990 | - | - |
| Cypher min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.964 | 0.990 | 0.984 | 0.969 | - | - |
| Cypher min(a) index pN N ms N check N ok | 1.000 ref | 1.041 | 1.000 | 0.990 | 1.000 | - | - |
| SQL ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.978 | 1.013 | 1.030 | 0.968 | - | - |
| SQL a ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.024 | 1.020 | 1.088 | 1.022 | - | - |
| count(*) WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.874 | 1.060 | 0.998 | 1.132 | 195354fd74 (after d955107174, overlap) | - |
| count(*) WHERE a BETWEEN N AND N index pN N ms N check N ok | 1.000 ref | 1.046 | 1.205 | 0.983 | 1.065 | 195354fd74 (after d955107174, overlap) | - |
| max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.000 | 0.975 | 1.015 | 1.026 | - | - |
| min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.008 | 1.026 | 1.006 | 1.011 | - | - |
| min(a) index pN N ms N check N ok | 1.000 ref | 0.975 | 1.000 | 0.989 | 0.983 | - | - |

(* = figure named in the sweep SUMMARY; bold rows first.)

### minmaxsql JDK 25: Cypher count WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.104 | 1.000 | 0.1..0.165 |
| bc35db341d | 167 | 6 | 0.1055 | 1.014 | 0.101..0.23 |
| f9d9942762 | 171 | 6 | 0.099 | 0.952 | 0.093..0.108 |
| d955107174 | 172 | 6 | 0.0985 | 0.947 | 0.096..0.108 |
| 195354fd74 | 176 | 5 | 0.101 | 0.971 | 0.094..0.108 |

### minmaxsql JDK 25: count(*) WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.562 | 1.000 | 0.514..0.865 |
| bc35db341d | 167 | 6 | 0.5805 | 1.033 | 0.561..0.63 |
| f9d9942762 | 171 | 6 | 0.5595 | 0.996 | 0.511..0.677 |
| d955107174 | 172 | 6 | 0.6205 | 1.104 | 0.562..0.688 | <- step (worse)
| 195354fd74 | 176 | 5 | 0.688 | 1.224 | 0.546..0.977 |

### minmaxsql JDK 25: index API entries p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 11.64 | 1.000 | 11.28..11.82 |
| bc35db341d | 167 | 6 | 11.78 | 1.012 | 11.49..12.34 |
| f9d9942762 | 171 | 6 | 12.02 | 1.033 | 11.61..12.34 |
| d955107174 | 172 | 6 | 11.78 | 1.012 | 11.48..12.28 |
| 195354fd74 | 176 | 5 | 11.79 | 1.013 | 11.46..12.21 |

### minmaxsql JDK 25: index API first key p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.059 | 1.000 | 0.043..0.067 |
| bc35db341d | 167 | 6 | 0.0555 | 0.941 | 0.04..0.069 |
| f9d9942762 | 171 | 6 | 0.052 | 0.881 | 0.037..0.064 |
| d955107174 | 172 | 6 | 0.0555 | 0.941 | 0.048..0.07 |
| 195354fd74 | 176 | 5 | 0.057 | 0.966 | 0.042..0.07 |

### minmaxsql JDK 25: max(a) index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.2135 | 1.000 | 0.153..0.367 |
| bc35db341d | 167 | 6 | 0.3 | 1.405 | 0.154..0.349 |
| f9d9942762 | 171 | 6 | 0.164 | 0.768 | 0.158..0.325 |
| d955107174 | 172 | 6 | 0.159 | 0.745 | 0.153..0.376 |
| 195354fd74 | 176 | 5 | 0.259 | 1.213 | 0.158..0.441 | <- step (worse)

## minmaxsql JDK 21

clean rounds per SHA: 4971f09ce2 6, bc35db341d 6, f9d9942762 6, d955107174 6, 195354fd74 6

| figure | 4971f09ce2 | bc35db341d | f9d9942762 | d955107174 | 195354fd74 | step (worse) | step (better) |
|---|---|---|---|---|---|---|---|
| | pos 126 | pos 167 | pos 171 | pos 172 | pos 176 | | |
| **Cypher count WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 1.015 | 1.030 | 1.020 | 1.000 | - | - |
| **count(*) WHERE a = N index pN N ms N check N ok** * | 1.000 ref | 1.048 | 1.061 | 1.216 | 1.152 | f9d9942762 (after bc35db341d, overlap) | - |
| **index API entries p50** * | 1.000 ref | 1.000 | 0.999 | 1.008 | 0.989 | - | - |
| **index API first key p50** * | 1.000 ref | 0.957 | 1.072 | 0.971 | 0.827 | - | 195354fd74 (after d955107174, overlap) |
| **max(a) index pN N ms N check N ok** * | 1.000 ref | 0.772 | 1.162 | 0.635 | 0.497 | - | d955107174 (after f9d9942762, overlap) |
| Cypher ORDER BY LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 0.944 | 0.899 | 0.910 | 0.910 | - | bc35db341d (after 4971f09ce2, overlap) |
| Cypher count WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.933 | 0.966 | 0.968 | 1.011 | - | - |
| Cypher max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.057 | 0.994 | 0.920 | 1.006 | - | - |
| Cypher max(a) index pN N ms N check N ok | 1.000 ref | 1.011 | 1.011 | 1.053 | 1.064 | d955107174 (after f9d9942762, overlap) | - |
| Cypher min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.056 | 1.078 | 0.994 | 1.045 | - | - |
| Cypher min(a) index pN N ms N check N ok | 1.000 ref | 1.032 | 1.000 | 1.074 | 1.063 | d955107174 (after f9d9942762, overlap) | - |
| SQL ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.030 | 1.030 | 1.002 | 1.015 | - | - |
| SQL a ORDER BY a LIMIT N WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.040 | 1.000 | 1.065 | 1.082 | d955107174 (after f9d9942762, overlap) | - |
| count(*) WHERE a < N index pN N ms N check N ok | 1.000 ref | 0.849 | 1.061 | 0.912 | 0.837 | - | d955107174 (after f9d9942762, overlap) |
| count(*) WHERE a BETWEEN N AND N index pN N ms N check N ok | 1.000 ref | 1.027 | 1.073 | 1.007 | 0.998 | - | - |
| max(a) WHERE a < N index pN N ms N check N ok | 1.000 ref | 1.008 | 1.040 | 1.000 | 0.987 | - | - |
| min(a) WHERE a > N index pN N ms N check N ok | 1.000 ref | 1.006 | 1.015 | 1.025 | 1.019 | - | - |
| min(a) index pN N ms N check N ok | 1.000 ref | 1.027 | 1.041 | 1.050 | 1.041 | - | - |

(* = figure named in the sweep SUMMARY; bold rows first.)

### minmaxsql JDK 21: Cypher count WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.0985 | 1.000 | 0.094..0.101 |
| bc35db341d | 167 | 6 | 0.1 | 1.015 | 0.097..0.102 |
| f9d9942762 | 171 | 6 | 0.1015 | 1.030 | 0.094..0.111 |
| d955107174 | 172 | 6 | 0.1005 | 1.020 | 0.097..0.194 |
| 195354fd74 | 176 | 6 | 0.0985 | 1.000 | 0.095..0.108 |

### minmaxsql JDK 21: count(*) WHERE a = N index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.5085 | 1.000 | 0.493..0.572 |
| bc35db341d | 167 | 6 | 0.533 | 1.048 | 0.498..1.117 |
| f9d9942762 | 171 | 6 | 0.5395 | 1.061 | 0.532..0.574 | <- step (worse)
| d955107174 | 172 | 6 | 0.6185 | 1.216 | 0.562..0.904 |
| 195354fd74 | 176 | 6 | 0.586 | 1.152 | 0.558..0.874 |

### minmaxsql JDK 21: index API entries p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 12.05 | 1.000 | 11.92..12.34 |
| bc35db341d | 167 | 6 | 12.05 | 1.000 | 11.75..12.25 |
| f9d9942762 | 171 | 6 | 12.03 | 0.999 | 11.69..12.27 |
| d955107174 | 172 | 6 | 12.14 | 1.008 | 11.97..12.29 |
| 195354fd74 | 176 | 6 | 11.91 | 0.989 | 11.72..12.78 |

### minmaxsql JDK 21: index API first key p50

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.0695 | 1.000 | 0.053..0.093 |
| bc35db341d | 167 | 6 | 0.0665 | 0.957 | 0.047..0.073 |
| f9d9942762 | 171 | 6 | 0.0745 | 1.072 | 0.065..0.091 |
| d955107174 | 172 | 6 | 0.0675 | 0.971 | 0.056..0.103 |
| 195354fd74 | 176 | 6 | 0.0575 | 0.827 | 0.051..0.091 | <- step (better)

### minmaxsql JDK 21: max(a) index pN N ms N check N ok

| SHA | pos | clean n | median | x ref | min..max |
|---|---|---|---|---|---|
| 4971f09ce2 | 126 | 6 | 0.342 | 1.000 | 0.166..0.44 |
| bc35db341d | 167 | 6 | 0.264 | 0.772 | 0.156..0.416 |
| f9d9942762 | 171 | 6 | 0.3975 | 1.162 | 0.256..0.445 |
| d955107174 | 172 | 6 | 0.217 | 0.635 | 0.154..0.407 | <- step (better)
| 195354fd74 | 176 | 6 | 0.17 | 0.497 | 0.15..0.384 |

## Steps of the focus figures

- minmaxsql jdk25: Cypher count WHERE a = N index pN N ms N check N ok: no persistent move of more than 5 % inside the range
- minmaxsql jdk25: count(*) WHERE a = N index pN N ms N check N ok: worse step at d955107174 (overlap); the commits are `git log --oneline f9d9942762..d955107174`
- minmaxsql jdk25: index API entries p50: no persistent move of more than 5 % inside the range
- minmaxsql jdk25: index API first key p50: no persistent move of more than 5 % inside the range
- minmaxsql jdk25: max(a) index pN N ms N check N ok: worse step at 195354fd74 (overlap); the commits are `git log --oneline d955107174..195354fd74`
- minmaxsql jdk21: Cypher count WHERE a = N index pN N ms N check N ok: no persistent move of more than 5 % inside the range
- minmaxsql jdk21: count(*) WHERE a = N index pN N ms N check N ok: worse step at f9d9942762 (overlap); the commits are `git log --oneline bc35db341d..f9d9942762`
- minmaxsql jdk21: index API entries p50: no persistent move of more than 5 % inside the range
- minmaxsql jdk21: index API first key p50: better step at 195354fd74 (overlap); the commits are `git log --oneline d955107174..195354fd74`
- minmaxsql jdk21: max(a) index pN N ms N check N ok: better step at d955107174 (overlap); the commits are `git log --oneline f9d9942762..d955107174`
