Verified on the merge, `45004cd49e` (engine built from it), against `3d5e1a514c`, with OrderAlias from the issue: 1,000,000 vertices, p50 of 15 after 5, Temurin 25 with compact object headers and Temurin 21 in brackets. Every spelling now reads the index in order, and the answers are unchanged.

| query | `3d5e1a514c` | `45004cd49e` |
|---|---|---|
| `SELECT a AS c FROM V ORDER BY a ASC LIMIT 5` | 725 ms (800), scan + sort | 0.91 ms (0.93), index |
| `SELECT a AS c FROM V ORDER BY c ASC LIMIT 5` | 642 ms (735), scan + sort | 0.68 ms (0.69), index |
| `SELECT a AS c FROM V ORDER BY a DESC LIMIT 5` | 736 ms (784), scan + sort | 0.47 ms (0.45), index |
| `SELECT b FROM V ORDER BY a ASC LIMIT 5` | 758 ms (806), scan + sort | 0.63 ms (0.69), index |
