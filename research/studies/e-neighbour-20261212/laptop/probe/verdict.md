| arm | valid blocks | rows | median of block medians (s) | median (max/min - 1) | median CV | median busy share of its cores | median busy cpu s | median neighbour cpu s |
|---|---|---|---|---|---|---|---|---|
| QUIET | 2 (invalid 0) | 2 | 146.15 | - | - | 0.383 | 680.5 | 0.0 |
| LOADED_E | 2 (invalid 0) | 2 | 144.92 | - | - | 0.801 | 945.0 | 590.4 |
| LOADED_LPE | 2 (invalid 0) | 2 | 144.18 | - | - | 0.999 | 587.6 | 587.1 |

| arm / QUIET | ratio | 95% CI (bootstrap over blocks) | ratio within rule | CI upper bound within rule | complete | neighbour check | allowed |
|---|---|---|---|---|---|---|---|
| LOADED_E | 0.9916 | 0.9793 to 1.0042 | True | True | True | False | False |
| LOADED_LPE | 0.9865 | 0.9666 to 1.0070 | True | True | True | False | False |

Rows scored in every arm: True
Untimed work on the LOADED_E cores may run beside timed P-core cells: False
Untimed work on the LOADED_LPE cores may run beside timed P-core cells: False
