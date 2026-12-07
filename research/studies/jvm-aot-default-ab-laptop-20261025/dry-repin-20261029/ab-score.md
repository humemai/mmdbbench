# ab.py score: JDK 25 AOT cache default on the JVM wheel (main wheel)

ab.py --noise, ABBA, round 0 dropped. Ratio B/A, B = ARCADEDB_AOT=1 with the trained cache, A = ARCADEDB_AOT unset (the shipped default); < 1 means B is faster (time) or smaller (RSS). Z = A again: the A/A control. A round's figure is the median of its 2 cold processes (cold_*, first_*) or of its 1 steady process(es). gate = part of the README rule.

| figure | gate (B/A upper end) | pair | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| cold_total_ms | < 0.85 | B | 0 | - | - | too few clean pairs (need >= 7) |
| cold_total_ms | < 0.85 | Z | 0 | - | - | too few clean pairs (need >= 7) |
| insert_300k_ms | <= 1.03 | B | 0 | - | - | too few clean pairs (need >= 7) |
| insert_300k_ms | <= 1.03 | Z | 0 | - | - | too few clean pairs (need >= 7) |
| lookups_ms | <= 1.03 | B | 0 | - | - | too few clean pairs (need >= 7) |
| lookups_ms | <= 1.03 | Z | 0 | - | - | too few clean pairs (need >= 7) |
| cypher_2hop_ms | <= 1.03 | B | 0 | - | - | too few clean pairs (need >= 7) |
| cypher_2hop_ms | <= 1.03 | Z | 0 | - | - | too few clean pairs (need >= 7) |
| peak_rss_mib | <= 1.1 | B | 0 | - | - | too few clean pairs (need >= 7) |
| peak_rss_mib | <= 1.1 | Z | 0 | - | - | too few clean pairs (need >= 7) |
| first_cypher_ms | reported | B | 0 | - | - | too few clean pairs (need >= 7) |
| first_sql_ms | reported | B | 0 | - | - | too few clean pairs (need >= 7) |
| cold_open_ms | reported | B | 0 | - | - | too few clean pairs (need >= 7) |
| cold_jvm_ms | reported | B | 0 | - | - | too few clean pairs (need >= 7) |
| cold_import_ms | reported | B | 0 | - | - | too few clean pairs (need >= 7) |
| cypher_2hop_warmup_ms | reported | B | 0 | - | - | too few clean pairs (need >= 7) |
| cold_peak_rss_mib | reported | B | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP default-on iff cold_total_ms B/A upper end < 0.85 AND insert_300k_ms, lookups_ms, cypher_2hop_ms upper ends <= 1.03 AND peak_rss_mib upper end <= 1.10 AND the A/A control is clean AND no COLLISION. Cold passes but a steady or RSS figure fails: KEEP OPT-IN (document when to enable it). Cold fails: DO NOT SHIP (default stays off). Weak: INCONCLUSIVE, rerun, never report.

- Gated figures (B/A 95% CI): cold_total_ms - vs < 0.85; insert_300k_ms - vs <= 1.03; lookups_ms - vs <= 1.03; cypher_2hop_ms - vs <= 1.03; peak_rss_mib - vs <= 1.1
- Arm runs excluded because the arm did not look as expected (aot_expectation_failed): 0
- Rounds scored (rows per arm): A 2, B 2, Z 2

## One-time and size figures (informational, from the cache creation of this OUT directory)

    train_noaot_wall_s 2.0
    train_aot_wall_s 4.4
    training_tmp_files_after_exit 1
    promote_run_wall_s 0.8 (cold_jvm_ms 294.014173, cold_total_ms 745.077016)
    cache_bytes 41971712 sha256 d8a8e4dccae8ce6a06c9d04a3819d8f3e20a2041154efd0aeab1674e0403bdcc
    a829d465dacd387ef78def80fb96311be8e5277047f367f6a9ef9fbb623943d1  $BUILD_SCRATCH/merged-wheels-4d012f3114/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
    2292d7fe9233e34ae757efd618ed032711c3cc44e804420894a255ef6eef77c3  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/aot_ab.py
    95c5dbff1443552e4fd2fcdc758d64d722a1438d30dca4f77a42353994ed833a  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/run_one.sh
    52eae45350ce71e30b375ef23ee4c0cc0c71680cb33855156f63c1c8a24aede6  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/env.sh

**Result: INCONCLUSIVE (weak): rerun with another OUT, never report (A/A cold_total_ms: 0 clean pairs (need 10); B vs A cold_total_ms: 0 clean pairs (need 10); A/A insert_300k_ms: 0 clean pairs (need 10); B vs A insert_300k_ms: 0 clean pairs (need 10); A/A lookups_ms: 0 clean pairs (need 10); B vs A lookups_ms: 0 clean pairs (need 10); A/A cypher_2hop_ms: 0 clean pairs (need 10); B vs A cypher_2hop_ms: 0 clean pairs (need 10); A/A peak_rss_mib: 0 clean pairs (need 10); B vs A peak_rss_mib: 0 clean pairs (need 10)).**
