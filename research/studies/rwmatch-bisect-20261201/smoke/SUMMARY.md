# rwmatch-bisect: smoke

State: finished: INVALID: the A/A control is no ratio, n=6; it needs 10 clean pairs and a ratio in 0.98 to 1.02

## Verdict lines

- INVALID: the A/A control is no ratio, n=6; it needs 10 clean pairs and a ratio in 0.98 to 1.02

## Stages (primary figure: per-run geometric mean of the three SQL MATCH p50; ratio test / ref, above 1 = test slower)

| stage | ref | test | ratio [95% CI] n | class | answers |
|---|---|---|---|---|---|
| aa | p0000 | p0000z | no ratio, n=6 | WEAK | same |

## Every figure

| figure | aa |
|---|---|
| API BFS getVertices (the answer) | - |
| Cypher [*1..4] count(DISTINCT b) | - |
| MATCH geomean3 | - |
| SQL MATCH maxDepth: 4 | - |
| SQL MATCH while $depth < 4 | - |
| SQL MATCH while, no where | - |
| SQL traverse | - |
| SQL traverse BREADTH_FIRST | - |
