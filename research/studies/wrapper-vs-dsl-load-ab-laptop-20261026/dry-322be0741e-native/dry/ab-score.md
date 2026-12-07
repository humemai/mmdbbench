# ab.py score: wrapper (insert_many / graph_batch) against plain statements, per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = the wrapper), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the rule. Z rows are the A/A control (A again). 'normalised' = the arm loaded fewer rows than the others (LOOP_N / LOOP_NE cap) and its time is scaled by rows_total / rows_loaded; shown only for a capped arm.

| wheel | shape | compared arm | figure | gate | clean pairs | median ratio | 95% CI | normalised | verdict |
|---|---|---|---|---|---|---|---|---|---|
| jvm | docs | B (SQL INSERT CONTENT :rows) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | B (SQL INSERT CONTENT :rows) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | B (SQL INSERT CONTENT :rows) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | B (SQL INSERT CONTENT :rows) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | C (per-row INSERT loop) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | C (per-row INSERT loop) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | C (per-row INSERT loop) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | C (per-row INSERT loop) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | D (Cypher UNWIND CREATE (vertices)) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | D (Cypher UNWIND CREATE (vertices)) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | D (Cypher UNWIND CREATE (vertices)) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | D (Cypher UNWIND CREATE (vertices)) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | E (SQL INSERT CONTENT json text) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | E (SQL INSERT CONTENT json text) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | E (SQL INSERT CONTENT json text) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | E (SQL INSERT CONTENT json text) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | Z (A/A) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | Z (A/A) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | Z (A/A) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | docs | Z (A/A) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | adj_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | C (Cypher UNWIND / MATCH / CREATE) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | C (Cypher UNWIND / MATCH / CREATE) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | C (Cypher UNWIND / MATCH / CREATE) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | C (Cypher UNWIND / MATCH / CREATE) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | C (Cypher UNWIND / MATCH / CREATE) | adj_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | adj_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | B (SQL INSERT CONTENT :rows) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | B (SQL INSERT CONTENT :rows) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | B (SQL INSERT CONTENT :rows) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | B (SQL INSERT CONTENT :rows) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | C (per-row INSERT loop) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | C (per-row INSERT loop) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | C (per-row INSERT loop) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | C (per-row INSERT loop) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | D (Cypher UNWIND CREATE (vertices)) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | D (Cypher UNWIND CREATE (vertices)) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | D (Cypher UNWIND CREATE (vertices)) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | D (Cypher UNWIND CREATE (vertices)) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | E (SQL INSERT CONTENT json text) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | E (SQL INSERT CONTENT json text) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | E (SQL INSERT CONTENT json text) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | E (SQL INSERT CONTENT json text) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | Z (A/A) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | Z (A/A) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | Z (A/A) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | docs | Z (A/A) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | adj_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | C (Cypher UNWIND / MATCH / CREATE) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | C (Cypher UNWIND / MATCH / CREATE) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | C (Cypher UNWIND / MATCH / CREATE) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | C (Cypher UNWIND / MATCH / CREATE) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | C (Cypher UNWIND / MATCH / CREATE) | adj_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | total_s | yes | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | peak_rss_mib |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | gen_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | lookup_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | adj_s |  | 0 | - | - |  | too few clean pairs (need >= 7) |

## File bytes of the closed database (deterministic; median of the per-round ratio compared/A [min, max]; D of docs holds vertices, which carry edge-list heads)

| wheel | shape | arm | rounds | ratio | A bytes (median) |
|---|---|---|---|---|---|
| jvm | docs | B (SQL INSERT CONTENT :rows) | 1 | 1.0000 [1.0000, 1.0000] | 4458026 |
| jvm | docs | C (per-row INSERT loop) | 1 | 1.0000 [1.0000, 1.0000] | 4458026 |
| jvm | docs | D (Cypher UNWIND CREATE (vertices)) | 1 | 1.2499 [1.2499, 1.2499] | 4458026 |
| jvm | docs | E (SQL INSERT CONTENT json text) | 1 | 1.0000 [1.0000, 1.0000] | 4458026 |
| jvm | docs | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 4458026 |
| jvm | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | 1 | 1.2608 [1.2608, 1.2608] | 4523517 |
| jvm | graph | C (Cypher UNWIND / MATCH / CREATE) | 1 | 1.2608 [1.2608, 1.2608] | 4523517 |
| jvm | graph | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 4523517 |
| native | docs | B (SQL INSERT CONTENT :rows) | 1 | 1.0000 [1.0000, 1.0000] | 4458008 |
| native | docs | C (per-row INSERT loop) | 1 | 1.0000 [1.0000, 1.0000] | 4458008 |
| native | docs | D (Cypher UNWIND CREATE (vertices)) | 1 | 1.2499 [1.2499, 1.2499] | 4458008 |
| native | docs | E (SQL INSERT CONTENT json text) | 1 | 1.0000 [1.0000, 1.0000] | 4458008 |
| native | docs | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 4458008 |
| native | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | 1 | 1.2608 [1.2608, 1.2608] | 4523499 |
| native | graph | C (Cypher UNWIND / MATCH / CREATE) | 1 | 1.2608 [1.2608, 1.2608] | 4523499 |
| native | graph | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 4523499 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): per statement arm S, the wrapper EARNS ITS KEEP when the lower CI bound of the S/A total_s median ratio is > 1.05; S makes it REDUNDANT when the upper bound is < 1.03; otherwise CLOSE. Cell: REDUNDANT if any arm is redundant, EARNS if all earn, else CLOSE. Valid only with >= 10 clean pairs per arm, CI width <= 0.1 or <= 0.1 x the median, a clean A/A control (>= 10 pairs, CI contains 1.00, RSS median ratio in [0.95, 1.05]), no COLLISION.

| wheel | shape | statement arm | total_s pairs | total_s ratio [CI] | normalised | wrapper speedup over S (1/ratio) [CI] | result for this arm |
|---|---|---|---|---|---|---|---|
| jvm | docs | B (SQL INSERT CONTENT :rows) | 0 | - |  | - | none |
| jvm | docs | C (per-row INSERT loop) | 0 | - |  | - | none |
| jvm | docs | D (Cypher UNWIND CREATE (vertices)) | 0 | - |  | - | none |
| jvm | docs | E (SQL INSERT CONTENT json text) | 0 | - |  | - | none |
| jvm | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | 0 | - |  | - | none |
| jvm | graph | C (Cypher UNWIND / MATCH / CREATE) | 0 | - |  | - | none |
| native | docs | B (SQL INSERT CONTENT :rows) | 0 | - |  | - | none |
| native | docs | C (per-row INSERT loop) | 0 | - |  | - | none |
| native | docs | D (Cypher UNWIND CREATE (vertices)) | 0 | - |  | - | none |
| native | docs | E (SQL INSERT CONTENT json text) | 0 | - |  | - | none |
| native | graph | B (SQL CREATE VERTEX + CREATE EDGE by key) | 0 | - |  | - | none |
| native | graph | C (Cypher UNWIND / MATCH / CREATE) | 0 | - |  | - | none |

## Cell verdicts (generated)

| wheel | shape | wrapper |
|---|---|---|
| jvm | docs | WEAK (not reportable) |
| jvm | graph | WEAK (not reportable) |
| native | docs | WEAK (not reportable) |
| native | graph | WEAK (not reportable) |

WEAK: jvm-docs A/A control: 0 clean pairs on total_s (need 10); jvm-docs A/A peak RSS median ratio None outside [0.95, 1.05]; jvm-docs SQL INSERT CONTENT :rows: 0 clean pairs on total_s (need 10); jvm-docs per-row INSERT loop: 0 clean pairs on total_s (need 10); jvm-docs Cypher UNWIND CREATE (vertices): 0 clean pairs on total_s (need 10); jvm-docs SQL INSERT CONTENT json text: 0 clean pairs on total_s (need 10); jvm-graph A/A control: 0 clean pairs on total_s (need 10); jvm-graph A/A peak RSS median ratio None outside [0.95, 1.05]; jvm-graph SQL CREATE VERTEX + CREATE EDGE by key: 0 clean pairs on total_s (need 10); jvm-graph Cypher UNWIND / MATCH / CREATE: 0 clean pairs on total_s (need 10); native-docs A/A control: 0 clean pairs on total_s (need 10); native-docs A/A peak RSS median ratio None outside [0.95, 1.05]; native-docs SQL INSERT CONTENT :rows: 0 clean pairs on total_s (need 10); native-docs per-row INSERT loop: 0 clean pairs on total_s (need 10); native-docs Cypher UNWIND CREATE (vertices): 0 clean pairs on total_s (need 10); native-docs SQL INSERT CONTENT json text: 0 clean pairs on total_s (need 10); native-graph A/A control: 0 clean pairs on total_s (need 10); native-graph A/A peak RSS median ratio None outside [0.95, 1.05]; native-graph SQL CREATE VERTEX + CREATE EDGE by key: 0 clean pairs on total_s (need 10); native-graph Cypher UNWIND / MATCH / CREATE: 0 clean pairs on total_s (need 10)
