Verified on the merge, `4be91b595c` (engine built from it), against `3d5e1a514c`: 2,000,000 vertices in 8 buckets, 12 cores, p50 of 9 after 5, Temurin 25 with compact object headers and Temurin 21 in brackets. Every answer equals the SQL one (sums to the last digits you mentioned).

| openCypher | `3d5e1a514c` | `4be91b595c` |
|---|---|---|
| `MATCH (n:V) RETURN sum(n.x)` | 680 ms (752), 1.0 cores | 84 ms (93), 10.5 cores |
| `MATCH (n:V) RETURN n.grp, count(*), sum(n.x)` | 973 ms (1,146) | 141 ms (150) |
| `MATCH (n:V) WHERE n.x > 0.5 RETURN count(*)` | 657 ms (722) | 94 ms (85) |
| `MATCH (n:V) RETURN max(n.x)` | 684 ms (706) | 83 ms (87) |
| `MATCH (n:V) WHERE n.x > 0.5 RETURN n.grp, count(*)` | 787 ms (870) | 117 ms (120) |

openCypher is now ahead of SQL on four of the five (SQL `sum(x)` 128 ms, the group-by 221 ms on Temurin 25). `RETURN DISTINCT n.grp` and `count(DISTINCT n.grp)` stay on one thread (1,361 ms and 827 ms), as your note says. Glad the result surprised you in the right direction, and thank you.
