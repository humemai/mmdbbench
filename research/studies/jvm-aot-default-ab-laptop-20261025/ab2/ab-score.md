# ab.py score: JDK 25 AOT cache default on the JVM wheel (main wheel)

ab.py --noise, ABBA, round 0 dropped. Ratio B/A, B = ARCADEDB_AOT=1 with the trained cache, A = ARCADEDB_AOT unset (the shipped default); < 1 means B is faster (time) or smaller (RSS). Z = A again: the A/A control. A round's figure is the median of its 5 cold processes (cold_*, first_*) or of its 1 steady process(es). gate = part of the README rule.

| figure | gate (B/A upper end) | pair | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| cold_total_ms | < 0.85 | B | 18 | 0.653 | [0.648, 0.658] | B better by 34 to 35 percent |
| cold_total_ms | < 0.85 | Z | 18 | 1.004 | [0.992, 1.017] | no detectable difference |
| insert_300k_ms | <= 1.03 | B | 18 | 1.000 | [0.948, 1.036] | no detectable difference |
| insert_300k_ms | <= 1.03 | Z | 18 | 0.999 | [0.969, 1.040] | no detectable difference |
| lookups_ms | <= 1.03 | B | 18 | 0.931 | [0.877, 1.002] | no detectable difference |
| lookups_ms | <= 1.03 | Z | 18 | 0.953 | [0.922, 1.004] | no detectable difference |
| cypher_2hop_ms | <= 1.03 | B | 18 | 0.943 | [0.902, 0.996] | B better by 0 to 10 percent |
| cypher_2hop_ms | <= 1.03 | Z | 18 | 0.981 | [0.947, 1.043] | no detectable difference |
| peak_rss_mib | <= 1.1 | B | 18 | 1.009 | [0.940, 1.074] | no detectable difference |
| peak_rss_mib | <= 1.1 | Z | 18 | 0.954 | [0.932, 1.002] | no detectable difference |
| first_cypher_ms | reported | B | 18 | 0.455 | [0.431, 0.489] | B better by 51 to 57 percent |
| first_sql_ms | reported | B | 18 | 0.579 | [0.562, 0.590] | B better by 41 to 44 percent |
| cold_open_ms | reported | B | 18 | 0.482 | [0.475, 0.489] | B better by 51 to 53 percent |
| cold_jvm_ms | reported | B | 18 | 0.921 | [0.911, 0.930] | B better by 7 to 9 percent |
| cold_import_ms | reported | B | 18 | 1.007 | [1.005, 1.010] | B worse by 0 to 1 percent |
| cypher_2hop_warmup_ms | reported | B | 18 | 0.750 | [0.662, 0.783] | B better by 22 to 34 percent |
| cold_peak_rss_mib | reported | B | 18 | 0.928 | [0.902, 0.961] | B better by 4 to 10 percent |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP default-on iff cold_total_ms B/A upper end < 0.85 AND insert_300k_ms, lookups_ms, cypher_2hop_ms upper ends <= 1.03 AND peak_rss_mib upper end <= 1.10 AND the A/A control is clean AND no COLLISION. Cold passes but a steady or RSS figure fails: KEEP OPT-IN (document when to enable it). Cold fails: DO NOT SHIP (default stays off). Weak: INCONCLUSIVE, rerun, never report.

- Gated figures (B/A 95% CI): cold_total_ms [0.648, 0.658] vs < 0.85; insert_300k_ms [0.948, 1.036] vs <= 1.03; lookups_ms [0.877, 1.002] vs <= 1.03; cypher_2hop_ms [0.902, 0.996] vs <= 1.03; peak_rss_mib [0.940, 1.074] vs <= 1.1
- Arm runs excluded because the arm did not look as expected (aot_expectation_failed): 0
- Rounds scored (rows per arm): A 19, B 19, Z 19

## One-time and size figures (informational, from the cache creation of this OUT directory)

    train_noaot_wall_s 2.8
    train_aot_wall_s 4.5
    training_tmp_files_after_exit 1
    promote_run_wall_s 0.7 (cold_jvm_ms 275.835162, cold_total_ms 667.562416)
    cache_bytes 41529344 sha256 e83152f5c63b43732f515f6c665df277bf53b3484ed6f125c596a2dcb852b2d0
    1df4d16f396f42edb87bc38349ccd0758e4e5f57e22bef51cfecd2f5b910b255  $BUILD_SCRATCH/jvm-glue-repin-413f54ffe1/dl/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
    2292d7fe9233e34ae757efd618ed032711c3cc44e804420894a255ef6eef77c3  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/aot_ab.py
    95c5dbff1443552e4fd2fcdc758d64d722a1438d30dca4f77a42353994ed833a  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/run_one.sh
    bce16720ab158b4f9055947ed8920d7a99d338e909ff378f8ddd2c65fe710639  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/env.sh

**Result: KEEP OPT-IN: document when to enable it (insert_300k_ms upper end 1.036 > 1.03).**
