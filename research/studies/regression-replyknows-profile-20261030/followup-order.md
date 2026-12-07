Follow-up with one more untimed check, on the hypothesis above (the queries that run first make the difference). Same program and jars as the `Where the difference shows` section (`e5040d0339` against `888b83c926`, 6 fresh JVMs per arm in each order, A and B alternating, 2 CPUs pinned, JDK 25), `sweep` mode, once in the benchmark's order and once with `replyknows` first (the attached program with one change: `sweep()` runs the queries in the order of `-Dsweep.order=replyknows,knows2,tagcreator`, default unchanged). B/A is the ratio of the medians of the per-JVM medians, above 1 means main is slower.

| Query | B/A, sweep order (position) | per-round B/A: median, min, max | B/A, replyknows first (position) | per-round B/A: median, min, max |
|---|---:|---|---:|---|
| `replyknows` | 1.075 (third) | 1.034, 0.802, 1.165 | 0.934 (first) | 0.883, 0.727, 1.186 |
| `knows2` | 0.965 (first) | 0.970, 0.850, 1.015 | 0.921 (second) | 0.922, 0.874, 0.962 |
| `tagcreator` | 0.988 (second) | 0.953, 0.854, 1.283 | 1.059 (third) | 1.056, 0.727, 1.345 |

With `replyknows` first, main is not slower on it; the query that runs third is the one where main looks slower, in both orders. That fits the reading that the earlier shapes are involved. Two limits: 6 JVMs per arm give wide per-round ranges, and a `replyknows` that runs first is measured in a much colder state (median of the first timed run 85.33 ms on 26.10.2, against 36.53 ms when it runs third), so this narrows the question rather than settles it. We have not run JIT compilation or inlining logs.
