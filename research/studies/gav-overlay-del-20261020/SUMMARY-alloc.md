
q1 (1-hop count), MB allocated per query, median of runs
| build | mode | runs | compacted | overlay-add | rebuilt | overlay-delv | rebuilt2 | overlay-dele |
|---|---|---|---|---|---|---|---|---|
| 58e00054b1 | SYNCHRONOUS | 1 | 1.00 | 7.40 | 1.00 | 15.80 | 1.00 | 13.00 |
| 58e00054b1 | ASYNCHRONOUS | 1 | 1.00 | 7.40 | 1.00 | 15.80 | 1.00 | 13.00 |
| 63c58767c2 | SYNCHRONOUS | 2 | 1.00 | 1.01 | 1.00 | 3.21 | 1.00 | 1.01 |
| 63c58767c2 | ASYNCHRONOUS | 1 | 1.00 | 1.01 | 1.00 | 3.21 | 1.00 | 1.01 |
| d576456843 | SYNCHRONOUS | 2 | 1.00 | 1.01 | 1.00 | 1.00 | 1.00 | 1.01 |
| d576456843 | ASYNCHRONOUS | 1 | 1.00 | 1.01 | 1.00 | 1.00 | 1.00 | 1.01 |

q2 (2-hop count), MB allocated per query, median of runs
| build | mode | runs | compacted | overlay-add | rebuilt | overlay-delv | rebuilt2 | overlay-dele |
|---|---|---|---|---|---|---|---|---|
| 58e00054b1 | SYNCHRONOUS | 1 | 24.94 | 75.34 | 24.94 | 125.73 | 24.93 | 125.69 |
| 58e00054b1 | ASYNCHRONOUS | 1 | 24.94 | 75.34 | 24.94 | 125.73 | 24.93 | 125.69 |
| 63c58767c2 | SYNCHRONOUS | 2 | 24.94 | 24.96 | 24.94 | 24.96 | 24.93 | 24.96 |
| 63c58767c2 | ASYNCHRONOUS | 1 | 24.94 | 24.96 | 24.94 | 24.96 | 24.93 | 24.96 |
| d576456843 | SYNCHRONOUS | 2 | 24.94 | 24.96 | 24.94 | 24.96 | 24.93 | 24.96 |
| d576456843 | ASYNCHRONOUS | 1 | 24.94 | 24.96 | 24.94 | 24.96 | 24.93 | 24.96 |

no-view counts equal the last overlay phase: {'58e00054b1': '1/1', '63c58767c2': '3/3', 'd576456843': '3/3'}
