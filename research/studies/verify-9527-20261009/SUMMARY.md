# Verify #9527 (merged as fd407f1bc0, closes #9496), with #9526 and #9530 (2026-10-09, laptop)

Builds: A = main 6e067d99dd (CI run 37818629621, before #9526, #9527 and #9530), B = main fd407f1bc0 (CI run 37842207157). `~/build-scratch/perf-9496/lib-base` was 0f40cf7916, not the af4ce03048-era base, so A follows the coordinator's fallback. Same driver as the #9496 hunt (`OlapQ1.java`, `run.sh`, `dump.sh`, `compare.py`, `abrun.py` with throttle_ms and the gate, `mem.sh`), SF1 and SF10 lineitem with the lane schema and the l_shipdate index.

## Answers
- SF1, JDK 25: all queries (q1, top_parts, q6, ship_mode, q1_nofilter, tp_cnt, q1_sums_plain, tp_all with all 200,000 groups in first-seen order, tp_all_lim) identical within 1e-11 relative (worst 3.0e-15). The sequential variants (`q1_seq`, `tp_seq`) are bit-identical.
- SF1, B on JDK 21: identical to A by the same rule (worst 1.4e-15); sequential variants bit-identical.
- SF10 top parts and tp_cnt: identical (worst 1.7e-16).
- B's plan for top parts shows `200000 groups by key exchange`; Q1 shows no exchange.

## Official A/B (21:00-21:13Z; cores 0-1, JDK 25 + CompactObjectHeaders, GATE_C=65, 14 rounds, 2 warm + 3 timed per JVM, throttle_ms rule, --noise; ab-verdicts.txt, out/)
13 clean pairs per query, 0 dropped; throttle_ms differences at most 21 ms; arms started at 58-65 C.

| query | A median ms | B median ms | ratio B / A [95% interval] | verdict |
|---|---|---|---|---|
| Q1 | 4,436 | 2,047 | 0.458 [0.448, 0.466] | B better by 53 to 55% |
| top parts | 3,029 | 1,276 | 0.420 [0.417, 0.434] | B better by 57 to 58% |
| Q6 | 273 | 243 | 0.899 [0.873, 0.910] | B better by 9 to 13% |
| ship mode | 771 | 518 | 0.669 [0.660, 0.681] | B better by 32 to 34% |

## SF10 top parts memory (cores 12-15, 4 workers, JDK 25, -Xmx4g, default budget 2,048 MB; mem/)

| build | budget peak reserved MB | refusals | max heap after GC MB | GC pauses | PROFILE aggregate step |
|---|---|---|---|---|---|
| A 6e067d99dd | 1,853.0 | 0 | 4,095 (heap full) | 433 | 87.8 s |
| B fd407f1bc0 | 874.6 | 0 | 2,805 | 77 | 22.3 s (2,000,000 groups by key exchange) |

The PROFILE times are single runs on the LP cores under GC pressure, so they are indicative only.

## PostgreSQL 18.6, same 2 cores (out/pg2.txt; pg2.sh)
The #9496 hunt's pg.sh fitted to cores 0-1 (1 parallel worker per gather), same SF1 CSV, l_shipdate index plus ANALYZE, package gated to 65 C before timing, 10 runs each through psql. Q1 median 441 ms (439-448); top parts 533 ms (507-548). Not interleaved with the ArcadeDB runs, so these are ratios of medians, not ab.py verdicts. ArcadeDB/PostgreSQL on Q1 went from about 10.1x (A) to 4.6x (B); on top parts from about 5.7x to 2.4x.

## Draft post-merge comment for #9527 (not posted)
Verified main at fd407f1bc0 against 6e067d99dd on TPC-H SF1 with the queries from #9496: JDK 25 with compact object headers, two laptop cores, 14 interleaved JVM pairs.
Q1 now takes 0.46 of its previous time (95 percent interval 0.45 to 0.47), top parts 0.42 (0.42 to 0.43), ship mode 0.67 and Q6 0.90.
Every answer is unchanged, including all 200,000 top parts groups in their order, within the last digit spread that parallel summation already had, and bit for bit where the scan is sequential.
At SF10 the top parts query now reserves 875 MB of the default query heap budget instead of 1,853 MB, with 77 GC pauses instead of 433.
On the same two cores PostgreSQL 18.6 runs Q1 in about 441 ms, so the gap went from about 10x to about 4.6x. Thanks for taking this so far so quickly.
