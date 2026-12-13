| arm | valid blocks | rows | median of block medians (s) | median (max/min - 1) | median CV | median E busy share | median E busy cpu s | median neighbour cpu s |
|---|---|---|---|---|---|---|---|---|
| QUIET | 6 (invalid 1) | 36 | 138.73 | 0.0314 | 0.0109 | 0.012 | 13.4 | 0.0 |
| LOADED | 2 (invalid 3) | 12 | 138.63 | 0.0343 | 0.0132 | 0.512 | 590.5 | 577.3 |

| LOADED/QUIET | 95% CI (bootstrap over blocks) | ratio within rule | CI upper bound within rule | complete | neighbour check |
|---|---|---|---|---|---|
| 0.9992 | 0.9914 to 1.0053 | True | True | False | True |

Rows scored in both arms: True
Untimed work on the E cores may run beside timed P-core cells: False
