Verified on the merge, `4be91b595c` (engine built from it), against `3d5e1a514c`, with TraverseCost from the issue: 200,000 vertices with 5 random out-edges each, 100 starts, p50 after 10 warm passes, Temurin 25 with compact object headers and Temurin 21 in brackets. Every count still equals the vertex API's.

| query | `3d5e1a514c` | `4be91b595c` |
|---|---|---|
| `TRAVERSE out('E') FROM ? MAXDEPTH 4` | 2.84 ms (2.97) | 1.40 ms (1.52) |
| the same with `STRATEGY BREADTH_FIRST` | 2.62 ms (2.64) | 1.15 ms (1.32) |

Thank you.
