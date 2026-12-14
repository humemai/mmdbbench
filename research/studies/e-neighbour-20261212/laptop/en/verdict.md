| arm | valid blocks | rows | median of block medians (s) | median (max/min - 1) | median CV | median busy share of its cores | median busy cpu s | median neighbour cpu s |
|---|---|---|---|---|---|---|---|---|
| QUIET | 6 (invalid 1) | 24 | 147.95 | 0.0206 | 0.0095 | 0.023 | 41.9 | 0.0 |
| LOADED_E | 6 (invalid 0) | 24 | 147.84 | 0.0277 | 0.0124 | 0.519 | 631.1 | 612.6 |
| LOADED_LPE | 6 (invalid 0) | 24 | 148.33 | 0.0311 | 0.0133 | 0.999 | 614.3 | 614.0 |

| arm / QUIET | ratio | 95% CI (bootstrap over blocks) | ratio within rule | CI upper bound within rule | complete | neighbour check | allowed |
|---|---|---|---|---|---|---|---|
| LOADED_E | 0.9993 | 0.9921 to 1.0061 | True | True | True | True | True |
| LOADED_LPE | 1.0025 | 0.9939 to 1.0104 | True | True | True | True | True |

Rows scored in every arm: True
Untimed work on the LOADED_E cores may run beside timed P-core cells: True
Untimed work on the LOADED_LPE cores may run beside timed P-core cells: True
