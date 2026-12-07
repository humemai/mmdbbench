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

    train_noaot_wall_s 2.3
    train_aot_wall_s 4.6
    training_tmp_files_after_exit 1
    promote_run_wall_s 0.8 (cold_jvm_ms 301.716685, cold_total_ms 742.212363)
    cache_bytes 40685568 sha256 32db5fb13b49bce664c18194fe124f73de1727e62ff033fc0aa7ed7739929770
    88ace8b0953eb4dcaa6eb8f565449ef1798dd9050ef51fb64916f0b3411ae600  $BUILD_SCRATCH/wheel-main-78e97b1cff/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl
    f5adf0bf5b7c1a4b06d3982e1438cf8f66b257a8258587e00608eb8eedb5cb73  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/aot_ab.py
    95c5dbff1443552e4fd2fcdc758d64d722a1438d30dca4f77a42353994ed833a  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/run_one.sh
    79f6f311a551089a18fc693c3f5f133309a2b676a2f8b0a5cc5aaff28aa8ddfd  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-aot-default-ab-laptop-20261025/env.sh

**Result: INCONCLUSIVE (weak): rerun with another OUT, never report (A/A cold_total_ms: 0 clean pairs (need 10); B vs A cold_total_ms: 0 clean pairs (need 10); A/A insert_300k_ms: 0 clean pairs (need 10); B vs A insert_300k_ms: 0 clean pairs (need 10); A/A lookups_ms: 0 clean pairs (need 10); B vs A lookups_ms: 0 clean pairs (need 10); A/A cypher_2hop_ms: 0 clean pairs (need 10); B vs A cypher_2hop_ms: 0 clean pairs (need 10); A/A peak_rss_mib: 0 clean pairs (need 10); B vs A peak_rss_mib: 0 clean pairs (need 10)).**
