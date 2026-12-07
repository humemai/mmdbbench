Dry run 2026-10-30 09:23 (untimed, cores 14,15, through tools/quiet_build.sh, `NIGHT_DRY=1`, rounds 0..1, SCALE 10: N = 10000, 200 timed queries per block, equal explicit heaps; no claims).
**12 of 12 dry runs CHECK ok** (2 cells x 3 arms x 2 rounds; the run table has 12 runs).

| cell | arm | round | CHECK ok | run s | build s | timed s | check s | failed CHECK |
|---|---|---|---|---|---|---|---|---|
| dbp1536 | A | 0 | yes | 29 | 24.4 | 2.9 | 1.0 | - |
| dbp1536 | A | 1 | yes | 30 | 25.0 | 3.1 | 1.2 | - |
| dbp1536 | B | 0 | yes | 30 | 24.6 | 3.1 | 1.2 | - |
| dbp1536 | B | 1 | yes | 30 | 24.5 | 2.8 | 1.2 | - |
| dbp1536 | Z | 0 | yes | 31 | 25.9 | 3.0 | 1.1 | - |
| dbp1536 | Z | 1 | yes | 29 | 24.4 | 2.8 | 0.9 | - |
| sift128 | A | 0 | yes | 14 | 8.0 | 3.3 | 1.3 | - |
| sift128 | A | 1 | yes | 15 | 8.5 | 3.6 | 1.2 | - |
| sift128 | B | 0 | yes | 13 | 7.8 | 3.1 | 1.1 | - |
| sift128 | B | 1 | yes | 14 | 8.2 | 3.2 | 1.2 | - |
| sift128 | Z | 0 | yes | 14 | 8.1 | 3.3 | 1.3 | - |
| sift128 | Z | 1 | yes | 14 | 8.2 | 3.7 | 1.3 | - |

- sift128: dry run median 14 s = overhead 1 s (JVM and uv start, data, database create) + load and build 8 s (x10) + timed blocks 3 s (x4) + reference check 1 s (x1) -> full-shape run about 97 s (a model: build time grows faster than linearly with N, per-query time with the index size).
- dbp1536: dry run median 30 s = overhead 1 s (JVM and uv start, data, database create) + load and build 25 s (x10) + timed blocks 3 s (x4) + reference check 1 s (x1) -> full-shape run about 259 s (a model: build time grows faster than linearly with N, per-query time with the index size).

One round = 2 cells x 3 arms x (run + 30 s gate) = 21 min. Typical = rounds 0..12 plus one +2 top-up = 15 rounds = 5.2 h; cap = round 30 = 31 rounds with every gate at 120 s = 15.4 h.
Estimate: 5.2 h typical (cap 15.4 h).
