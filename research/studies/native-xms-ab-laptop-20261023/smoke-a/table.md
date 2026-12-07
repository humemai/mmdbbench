| arm | backend | max | -Xms MB | large docs s | large graph s | large young GCs | copied GB | GC s | GC share | eden max MB | large peak RSS MB | large end RSS MB | small peak RSS MB (cold/oltp/sql/graph) | open RSS MB (cold/oltp/sql/graph/large) | candidate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| d80 | native | 80pct | 0 | 18.8 | 13.6 | 250 | 5.22 | 8.7 | 26.5% | 51 | 756 | 757 | 79/153/208/539 | 65/65/65/65/65 | default |
| n256m80 | native | 80pct | 256 | incomplete | | | | | | | | | | | |
| n512m80 | native | 80pct | 512 | incomplete | | | | | | | | | | | |
| n1024m80 | native | 80pct | 1024 | 15.6 | 11.1 | 37 | 2.35 | 2.1 | 7.8% | 384 | 1043 | 1040 | 80/468/505/701 | 66/65/65/65/65 | no: oltp peak RSS 468 > 1.25 x 153; sql peak RSS 505 > 1.25 x 208; graph peak RSS 701 > 1.25 x 539 |
| n2048m80 | native | 80pct | 2048 | incomplete | | | | | | | | | | | |
| d50 | native | 50pct | 0 | incomplete | | | | | | | | | | | |
| n256m50 | native | 50pct | 256 | incomplete | | | | | | | | | | | |
| n512m50 | native | 50pct | 512 | incomplete | | | | | | | | | | | |
| n1024m50 | native | 50pct | 1024 | incomplete | | | | | | | | | | | |
| n2048m50 | native | 50pct | 2048 | incomplete | | | | | | | | | | | |
| nmax50 | native | 50pct | 15539 | incomplete | | | | | | | | | | | |
| jdef | jvm | 50pct | 485 | 10.9 | 7.9 | 22 | - | 0.8 | 3.9% | 1640 | 2840 | 2825 | 158/1339/1404/2559 | 135/137/135/138/137 | JVM (reference) |
| jmax50 | jvm | 50pct | 15539 | incomplete | | | | | | | | | | | |

Small workloads, young GCs and GC share per arm (cold/oltp/sql/graph):

| arm | young GCs | GC share % |
|---|---|---|
| d80 | 0/53/376/603 | 0.0/2.7/8.0/24.4 |
| n1024m80 | 0/6/43/87 | 0.0/0.9/1.6/7.7 |
| jdef | 1/5/28/39 | 2.1/1.1/1.8/2.7 |

best large GC time over native arms: 2.1 s; default arm d80. Candidates for stage B: none
