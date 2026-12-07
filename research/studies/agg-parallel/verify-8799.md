Verified on the merge, `4be91b595c` (engine built from it), against `3d5e1a514c`, the build this was filed on: 2,000,000 vertices in 8 buckets, 12 cores, p50 of 9 after 5, Temurin 25 with compact object headers and Temurin 21 in brackets. The same 100 values come back from every form.

| query | `3d5e1a514c` | `4be91b595c` |
|---|---|---|
| `SELECT DISTINCT grp FROM V` | 1,185 ms (1,481), 1.5 cores | 94 ms (107), 10.1 cores |
| `SELECT DISTINCT grp FROM V WHERE x > 0.5` | 695 ms (859) | 102 ms (100) |
| `SELECT count(*) FROM (SELECT DISTINCT grp FROM V)` | 1,343 ms (1,514) | 98 ms (102) |
| `SELECT grp FROM V GROUP BY grp` (for reference) | 92 ms (111) | 94 ms (102) |

Thank you.
