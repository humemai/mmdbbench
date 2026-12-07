| figure | unit | older (`888b83c926`) | newer (`07c0cc742b`) | newer / older, sweep (95% interval) | clean pairs, sweep | newer / older, replication (95% interval) | clean pairs, replication |
|---|---|---|---|---|---|---|---|
| Cypher lookup, first pass | ms | 850.4 | 1007 | 1.158 [1.081, 1.262] | 11 (11 slower) | 1.144 [1.090, 1.191] | 12 (12 slower) |
| Cypher lookup, warm median latency | us | 2.869 | 3.259 | 1.127 [1.110, 1.147] | 11 (11 slower) | 1.143 [1.119, 1.165] | 12 (12 slower) |
| Cypher lookup, warm passes median | ms | 290.8 | 333.4 | 1.127 [1.107, 1.153] | 11 (11 slower) | 1.146 [1.130, 1.170] | 12 (12 slower) |
| SQL lookup, warm median latency (control) | us | 3.172 | 3.138 | 0.980 [0.974, 0.991] | 11 (2 slower) | 0.983 [0.976, 1.000] | 12 (3 slower) |
| Vector search top-10, p50 | ms | 0.336 | 0.407 | 1.246 [1.109, 1.377] | 10 (9 slower) | 1.206 [1.145, 1.287] | 18 (17 slower) |
| Vector search top-10, total of 300 | ms | 143.8 | 156.1 | 1.245 [1.159, 1.395] | 10 (9 slower) | 1.084 [1.041, 1.178] | 18 (15 slower) |
| Vector index build (not a search figure) | ms | 6154 | 5843 | 0.960 [0.943, 0.980] | 10 (0 slower) | 0.937 [0.931, 0.953] | 18 (0 slower) |

| figure | unit | older, sweep | newer, sweep | older, replication | newer, replication |
|---|---|---|---|---|---|
| Cypher lookup, first pass | ms | 852.4 | 972.3 | 850.4 | 1007 |
| Cypher lookup, warm median latency | us | 2.881 | 3.240 | 2.869 | 3.259 |
| Cypher lookup, warm passes median | ms | 294.1 | 330.1 | 290.8 | 333.4 |
| SQL lookup, warm median latency (control) | us | 3.207 | 3.129 | 3.172 | 3.138 |
| Vector search top-10, p50 | ms | 0.341 | 0.426 | 0.336 | 0.407 |
| Vector search top-10, total of 300 | ms | 138.2 | 167.0 | 143.8 | 156.1 |
| Vector index build (not a search figure) | ms | 6169 | 5928 | 6154 | 5843 |
