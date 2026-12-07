# rwmatch-bisect: main

State: finished: every rule is answered

## Verdict lines

- Phase 1 ended early after g2-148-308: STEP stages give 1.054 of the total 1.062
- SPREAD over (148, 308]: the pair gave 1.054 [1.010, 1.074] n=10, neither half is a step: (148, 250] 1.011 [0.966, 1.027] n=11 FLAT, (250, 308] 0.983 [0.958, 1.009] n=11 FLAT

## Stages (primary figure: per-run geometric mean of the three SQL MATCH p50; ratio test / ref, above 1 = test slower)

| stage | ref | test | ratio [95% CI] n | class | answers |
|---|---|---|---|---|---|
| aa | p0000 | p0000z | 1.013 [0.975, 1.032] n=10 | FLAT | same |
| total | p0000 | p1056 | 1.062 [1.044, 1.076] n=10 | STEP | same |
| c1-condition | p0657 | p0852 | 1.015 [1.007, 1.029] n=10 | SMALL | same |
| c2-orblock | p0070 | p0148 | 1.006 [1.002, 1.010] n=11 | SMALL | same |
| c3-frontier | p0308 | p0309 | 0.997 [0.960, 1.039] n=10 | FLAT | same |
| c4-matchhop | p0852 | p0863 | 1.008 [0.997, 1.022] n=10 | FLAT | same |
| c5-heap-ridset | p1006 | p1040 | 1.013 [0.997, 1.029] n=11 | FLAT | same |
| g1-0-70 | p0000 | p0070 | 0.985 [0.958, 1.020] n=11 | FLAT | same |
| g2-148-308 | p0148 | p0308 | 1.054 [1.010, 1.074] n=10 | STEP | same |
| s-148-250 | p0148 | p0250 | 1.011 [0.966, 1.027] n=11 | FLAT | same |
| s-250-308 | p0250 | p0308 | 0.983 [0.958, 1.009] n=11 | FLAT | same |

## Every figure

| figure | aa | total | c1-condition | c2-orblock | c3-frontier | c4-matchhop | c5-heap-ridset | g1-0-70 | g2-148-308 | s-148-250 | s-250-308 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| API BFS getVertices (the answer) | 1.061 | 1.023 | 1.015 | 0.973 | 0.957 | 0.990 | 1.187 | 1.040 | 1.020 | 1.008 | 0.813 |
| Cypher [*1..4] count(DISTINCT b) | 1.007 | 0.955 | 0.990 | 1.010 | 0.997 | 1.007 | 1.020 | 0.965 | 1.015 | 1.013 | 0.990 |
| MATCH geomean3 | 1.013 | 1.062 | 1.015 | 1.006 | 0.997 | 1.008 | 1.013 | 0.985 | 1.054 | 1.011 | 0.983 |
| SQL MATCH maxDepth: 4 | 1.004 | 1.043 | 1.020 | 1.001 | 0.989 | 1.019 | 1.010 | 0.984 | 1.047 | 0.994 | 0.984 |
| SQL MATCH while $depth < 4 | 1.009 | 1.086 | 1.027 | 1.010 | 1.001 | 1.002 | 1.007 | 0.974 | 1.054 | 1.015 | 0.978 |
| SQL MATCH while, no where | 1.011 | 1.049 | 1.005 | 1.010 | 0.984 | 1.003 | 1.014 | 1.000 | 1.059 | 1.018 | 0.985 |
| SQL traverse | 0.989 | 1.098 | 1.010 | 1.000 | 1.061 | 1.001 | 1.026 | 1.000 | 1.018 | 1.008 | 0.990 |
| SQL traverse BREADTH_FIRST | 1.004 | 1.095 | 1.005 | 1.021 | 1.063 | 0.980 | 1.002 | 1.010 | 1.023 | 1.000 | 0.995 |
