# ab.py score: JDK 25 AOT cache default on the JVM wheel (main wheel)

ab.py --noise, ABBA, round 0 dropped. Ratio B/A, B = ARCADEDB_AOT=1 with the trained cache, A = ARCADEDB_AOT unset (the shipped default); < 1 means B is faster (time) or smaller (RSS). Z = A again: the A/A control. A round's figure is the median of its 5 cold processes (cold_*, first_*) or of its 1 steady process(es). gate = part of the README rule.

| figure | gate (B/A upper end) | pair | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| cold_total_ms | < 0.85 | B | 29 | 0.653 | [0.646, 0.656] | B better by 34 to 35 percent |
| cold_total_ms | < 0.85 | Z | 29 | 1.004 | [0.997, 1.014] | no detectable difference |
| insert_300k_ms | <= 1.03 | B | 29 | 1.015 | [0.989, 1.035] | no detectable difference |
| insert_300k_ms | <= 1.03 | Z | 29 | 1.027 | [0.999, 1.055] | no detectable difference |
| lookups_ms | <= 1.03 | B | 29 | 0.947 | [0.898, 1.004] | no detectable difference |
| lookups_ms | <= 1.03 | Z | 29 | 0.967 | [0.940, 1.033] | no detectable difference |
| cypher_2hop_ms | <= 1.03 | B | 29 | 1.021 | [0.922, 1.088] | no detectable difference |
| cypher_2hop_ms | <= 1.03 | Z | 29 | 0.980 | [0.948, 1.083] | no detectable difference |
| peak_rss_mib | <= 1.1 | B | 29 | 1.001 | [0.917, 1.072] | no detectable difference |
| peak_rss_mib | <= 1.1 | Z | 29 | 0.973 | [0.898, 1.074] | no detectable difference |
| first_cypher_ms | reported | B | 29 | 0.466 | [0.442, 0.483] | B better by 52 to 56 percent |
| first_sql_ms | reported | B | 29 | 0.579 | [0.563, 0.596] | B better by 40 to 44 percent |
| cold_open_ms | reported | B | 29 | 0.497 | [0.487, 0.509] | B better by 49 to 51 percent |
| cold_jvm_ms | reported | B | 29 | 0.925 | [0.918, 0.936] | B better by 6 to 8 percent |
| cold_import_ms | reported | B | 29 | 1.007 | [1.004, 1.009] | B worse by 0 to 1 percent |
| cypher_2hop_warmup_ms | reported | B | 29 | 0.684 | [0.640, 0.770] | B better by 23 to 36 percent |
| cold_peak_rss_mib | reported | B | 29 | 0.925 | [0.912, 0.956] | B better by 4 to 9 percent |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP default-on iff cold_total_ms B/A upper end < 0.85 AND insert_300k_ms, lookups_ms, cypher_2hop_ms upper ends <= 1.03 AND peak_rss_mib upper end <= 1.10 AND the A/A control is clean AND no COLLISION. Cold passes but a steady or RSS figure fails: KEEP OPT-IN (document when to enable it). Cold fails: DO NOT SHIP (default stays off). Weak: INCONCLUSIVE, rerun, never report.

- Gated figures (B/A 95% CI): cold_total_ms [0.646, 0.656] vs < 0.85; insert_300k_ms [0.989, 1.035] vs <= 1.03; lookups_ms [0.898, 1.004] vs <= 1.03; cypher_2hop_ms [0.922, 1.088] vs <= 1.03; peak_rss_mib [0.917, 1.072] vs <= 1.1
- Arm runs excluded because the arm did not look as expected (aot_expectation_failed): 0
- Rounds scored (rows per arm): A 31, B 31, Z 31

## One-time and size figures (informational, from the cache creation of this OUT directory)

    train_noaot_wall_s 2.9
    train_aot_wall_s 4.5
    training_tmp_files_after_exit 1
    promote_run_wall_s 0.8 (cold_jvm_ms 272.217241, cold_total_ms 684.308514)
    cache_bytes 41512960 sha256 06d54ef6a0218b5c7bca9069b3c25967ff9355f312254e462a133f90acfd4823
    1df4d16f396f42edb87bc38349ccd0758e4e5f57e22bef51cfecd2f5b910b255  $BUILD_SCRATCH/jvm-glue-repin-413f54ffe1/dl/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
    2292d7fe9233e34ae757efd618ed032711c3cc44e804420894a255ef6eef77c3  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/aot_ab.py
    95c5dbff1443552e4fd2fcdc758d64d722a1438d30dca4f77a42353994ed833a  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/run_one.sh
    bce16720ab158b4f9055947ed8920d7a99d338e909ff378f8ddd2c65fe710639  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/env.sh

**Result: INCONCLUSIVE (weak): rerun with another OUT, never report (B vs A cypher_2hop_ms: not resolved (CI [0.922, 1.088] wider than 0.10 and the bar 1.03 inside)).**
