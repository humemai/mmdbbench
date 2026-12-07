### Finding 1: triangle count over the view, repro and A/B (hunt/out)

| JDK | no view ms | with view ms | with view, no WHERE ms | with the change ms |
|---|---|---|---|---|
| 25 | 9994 | 6542 | 6649 | 2031 |
| 21 | 10707 | 6606 | 6701 | 2136 |

| A/B (tools/ab.py, B = the change) | clean pairs | B/A [95% interval] | verdict |
|---|---|---|---|
| h3f-pageid-jdk25 | 10 | 0.986 [0.943, 1.033] | no detectable difference |
| tri2-jdk21 | 9 | 0.324 [0.313, 0.337] | B better by 66 to 69 percent |
| tri2-jdk25 | 10 | 0.319 [0.311, 0.323] | B better by 68 to 69 percent |
