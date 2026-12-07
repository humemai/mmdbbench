Verified on the merge, `45004cd49e` (engine built from it), against `3d5e1a514c` and the heap prototype from the issue, with the same repro: 2,000,000 vertices in 8 buckets, 12 cores, p50 of 9 after 5, Temurin 25 with compact object headers and Temurin 21 in brackets. Every answer is identical to 9 decimals across the three builds. Since you mentioned you had not measured the timings:

| query | `3d5e1a514c` | heap prototype | `45004cd49e` |
|---|---|---|---|
| `SELECT x FROM V ORDER BY x DESC LIMIT 10` | 1,398 ms (1,517) | 823 ms (913) | 101 ms (103), 9.7 cores |
| `... WHERE grp < 50 ORDER BY x DESC LIMIT 10` | 822 ms (911) | 517 ms (566) | 117 ms (119) |
| `... ORDER BY x DESC SKIP 1000 LIMIT 10` | 3,950 ms (4,342) | 901 ms (944) | 165 ms (192) |
| `SELECT grp, sum(x) AS s ... GROUP BY grp ORDER BY s DESC LIMIT 10` (control) | 217 ms (237) | 202 ms (229) | 205 ms (253) |

The heap alone took the top 10 to about 820 ms; running the top-K in the workers is what brings it to about 100 ms. Thank you.
