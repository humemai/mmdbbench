# lane-layout-mini-e4-20261206: pre-registration addendum

REMOVE WHEN: the owner has the answer below and the mini layout is final (tae898/humem-ops#771).

Written 2026-12-06 before any timed claim. The rules R0 to R3 and R6, the grades, the cell and the seeds are those of `lane-layout-20261205/PREREG.md`, unchanged. This kit is a copy of that one with another placement set.

## Question

Can a compare lane on two E cores (12,14) work beside the three P-core compare lanes (0,2 / 4,6 / 8,10, siblings idle), with all lanes the same size (2 cpus), and does it change what the three P lanes get?

## Placements (mini, cpus)

| placement | slots |
| --- | --- |
| A (control, as today) | c1 0,2; c2 4,6; c3 8,10; bulk 12-17 |
| E4 | c1 0,2; c2 4,6; c3 8,10; c4 12,14; bulk 16,17 (13 and 15 idle) |
| E4b | c1 0,2; c2 4,6; c3 8,10; c4 12,14; bulk 13,15,16,17 |

System cpus 18,19 stay free in every placement.

## Label and rounds

Label `e4-w1` only: cell w1 (SQLite, compute), 5 rounds, seed 20261205. Reading: the per-slot grades of A against E4 and E4b, the NOWORSE lines (c1, c2, c3 of E4 and E4b against the same slots of A; c4 against c3 of A), the work and work per cpu against A. Not a benchmark result.
