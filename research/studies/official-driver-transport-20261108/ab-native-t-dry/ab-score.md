# ab.py score: prototype driver with transport http.client (T) against lean http.client (L), released driver 0.4.0 (X) and its copy Z (A/A); unit ab-native-t-dry

Ratio B / A, > 1 = B slower. Pair L -> T is T/L (gating), X -> Z is Z/X (control), L -> X is X/L (reference, the old study's gating pair), T -> X is X/T (improvement: > 1 = the released driver is slower than the prototype). Round 0 dropped by ab.py (--noise). Rule: README.md. Gating threshold 1.30 on ['sql.read1', 'cy.read1', 'sql.read100', 'sql.update1', 'sql.tx1'], A/A band [0.97, 1.03], >= 10 clean pairs.

RUNS: 8 client runs, 2 rounds. INVALID: none. WEAK: ['L->T p50_us cy.read1: 1 clean pairs (< 10)', 'L->T p50_us sql.read1: 1 clean pairs (< 10)', 'L->T p50_us sql.read100: 1 clean pairs (< 10)', 'L->T p50_us sql.tx1: 1 clean pairs (< 10)', 'L->T p50_us sql.update1: 1 clean pairs (< 10)', 'X->Z p50_us cy.read1: 1 clean pairs (< 10)', 'X->Z p50_us sql.read1: 1 clean pairs (< 10)', 'X->Z p50_us sql.read100: 1 clean pairs (< 10)', 'X->Z p50_us sql.tx1: 1 clean pairs (< 10)', 'X->Z p50_us sql.update1: 1 clean pairs (< 10)', "gating figures without a result for T: ['sql.read1', 'cy.read1', 'sql.read100', 'sql.update1', 'sql.tx1'] (an op that fails on the prototype is its own finding: see `fail`)"].

VERDICT (T vs L): WEAK, rerun (never reported)

TRANSPORT per arm (from the clients' own live-object check): {"L": {"runs": 2, "transport_used": ["lean"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": null}, "T": {"runs": 2, "transport_used": ["http.client"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": 1}, "X": {"runs": 2, "transport_used": ["httpx"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": null}, "Z": {"runs": 2, "transport_used": ["httpx"], "calls_re_sent_on_stale_connection": 0, "min_idle_connections_at_end": null}}

ANSWERS T against X by digest: 7 ops digested by both, 7 equal (cy.read1, cy.read100, ndjson.read5000, sql.noop, sql.read1, sql.read100, sql.read5000)

| pair | role | metric | op | clean pairs | median B/A | 95% CI |
|---|---|---|---|---|---|---|
| L -> T | gating | cpu_us | cy.bulk | 1 | - | - |
| L -> T | gating | cpu_us | cy.read1 | 1 | - | - |
| L -> T | gating | cpu_us | cy.read100 | 1 | - | - |
| L -> T | gating | cpu_us | ndjson.read5000 | 1 | - | - |
| L -> T | gating | cpu_us | ping | 1 | - | - |
| L -> T | gating | cpu_us | sql.bulk | 1 | - | - |
| L -> T | gating | cpu_us | sql.ins200 | 1 | - | - |
| L -> T | gating | cpu_us | sql.noop | 1 | - | - |
| L -> T | gating | cpu_us | sql.read1 | 1 | - | - |
| L -> T | gating | cpu_us | sql.read100 | 1 | - | - |
| L -> T | gating | cpu_us | sql.read5000 | 1 | - | - |
| L -> T | gating | cpu_us | sql.tx1 | 1 | - | - |
| L -> T | gating | cpu_us | sql.update1 | 1 | - | - |
| L -> T | gating | cpu_us | vec.sql | 1 | - | - |
| L -> T | gating | p50_us | cy.bulk | 1 | - | - |
| L -> T | gating | p50_us | cy.read1 | 1 | - | - |
| L -> T | gating | p50_us | cy.read100 | 1 | - | - |
| L -> T | gating | p50_us | ndjson.read5000 | 1 | - | - |
| L -> T | gating | p50_us | ping | 1 | - | - |
| L -> T | gating | p50_us | sql.bulk | 1 | - | - |
| L -> T | gating | p50_us | sql.ins200 | 1 | - | - |
| L -> T | gating | p50_us | sql.noop | 1 | - | - |
| L -> T | gating | p50_us | sql.read1 | 1 | - | - |
| L -> T | gating | p50_us | sql.read100 | 1 | - | - |
| L -> T | gating | p50_us | sql.read5000 | 1 | - | - |
| L -> T | gating | p50_us | sql.tx1 | 1 | - | - |
| L -> T | gating | p50_us | sql.update1 | 1 | - | - |
| L -> T | gating | p50_us | vec.sql | 1 | - | - |
| L -> T | gating | p95_us | cy.bulk | 1 | - | - |
| L -> T | gating | p95_us | cy.read1 | 1 | - | - |
| L -> T | gating | p95_us | cy.read100 | 1 | - | - |
| L -> T | gating | p95_us | ndjson.read5000 | 1 | - | - |
| L -> T | gating | p95_us | ping | 1 | - | - |
| L -> T | gating | p95_us | sql.bulk | 1 | - | - |
| L -> T | gating | p95_us | sql.ins200 | 1 | - | - |
| L -> T | gating | p95_us | sql.noop | 1 | - | - |
| L -> T | gating | p95_us | sql.read1 | 1 | - | - |
| L -> T | gating | p95_us | sql.read100 | 1 | - | - |
| L -> T | gating | p95_us | sql.read5000 | 1 | - | - |
| L -> T | gating | p95_us | sql.tx1 | 1 | - | - |
| L -> T | gating | p95_us | sql.update1 | 1 | - | - |
| L -> T | gating | p95_us | vec.sql | 1 | - | - |
| L -> T | gating | p99_us | cy.bulk | 1 | - | - |
| L -> T | gating | p99_us | cy.read1 | 1 | - | - |
| L -> T | gating | p99_us | cy.read100 | 1 | - | - |
| L -> T | gating | p99_us | ndjson.read5000 | 1 | - | - |
| L -> T | gating | p99_us | ping | 1 | - | - |
| L -> T | gating | p99_us | sql.bulk | 1 | - | - |
| L -> T | gating | p99_us | sql.ins200 | 1 | - | - |
| L -> T | gating | p99_us | sql.noop | 1 | - | - |
| L -> T | gating | p99_us | sql.read1 | 1 | - | - |
| L -> T | gating | p99_us | sql.read100 | 1 | - | - |
| L -> T | gating | p99_us | sql.read5000 | 1 | - | - |
| L -> T | gating | p99_us | sql.tx1 | 1 | - | - |
| L -> T | gating | p99_us | sql.update1 | 1 | - | - |
| L -> T | gating | p99_us | vec.sql | 1 | - | - |
| L -> X | reference-0.4.0 | cpu_us | cy.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | cy.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | cy.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | ndjson.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | ping | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.ins200 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.noop | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.tx1 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | sql.update1 | 0 | - | - |
| L -> X | reference-0.4.0 | cpu_us | vec.sql | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | cy.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | cy.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | cy.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | ndjson.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | ping | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.ins200 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.noop | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.tx1 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | sql.update1 | 0 | - | - |
| L -> X | reference-0.4.0 | p50_us | vec.sql | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | cy.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | cy.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | cy.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | ndjson.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | ping | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.ins200 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.noop | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.tx1 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | sql.update1 | 0 | - | - |
| L -> X | reference-0.4.0 | p95_us | vec.sql | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | cy.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | cy.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | cy.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | ndjson.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | ping | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.bulk | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.ins200 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.noop | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.read1 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.read100 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.read5000 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.tx1 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | sql.update1 | 0 | - | - |
| L -> X | reference-0.4.0 | p99_us | vec.sql | 0 | - | - |
| T -> X | improvement | cpu_us | cy.bulk | 0 | - | - |
| T -> X | improvement | cpu_us | cy.read1 | 0 | - | - |
| T -> X | improvement | cpu_us | cy.read100 | 0 | - | - |
| T -> X | improvement | cpu_us | ndjson.read5000 | 0 | - | - |
| T -> X | improvement | cpu_us | ping | 0 | - | - |
| T -> X | improvement | cpu_us | sql.bulk | 0 | - | - |
| T -> X | improvement | cpu_us | sql.ins200 | 0 | - | - |
| T -> X | improvement | cpu_us | sql.noop | 0 | - | - |
| T -> X | improvement | cpu_us | sql.read1 | 0 | - | - |
| T -> X | improvement | cpu_us | sql.read100 | 0 | - | - |
| T -> X | improvement | cpu_us | sql.read5000 | 0 | - | - |
| T -> X | improvement | cpu_us | sql.tx1 | 0 | - | - |
| T -> X | improvement | cpu_us | sql.update1 | 0 | - | - |
| T -> X | improvement | cpu_us | vec.sql | 0 | - | - |
| T -> X | improvement | p50_us | cy.bulk | 0 | - | - |
| T -> X | improvement | p50_us | cy.read1 | 0 | - | - |
| T -> X | improvement | p50_us | cy.read100 | 0 | - | - |
| T -> X | improvement | p50_us | ndjson.read5000 | 0 | - | - |
| T -> X | improvement | p50_us | ping | 0 | - | - |
| T -> X | improvement | p50_us | sql.bulk | 0 | - | - |
| T -> X | improvement | p50_us | sql.ins200 | 0 | - | - |
| T -> X | improvement | p50_us | sql.noop | 0 | - | - |
| T -> X | improvement | p50_us | sql.read1 | 0 | - | - |
| T -> X | improvement | p50_us | sql.read100 | 0 | - | - |
| T -> X | improvement | p50_us | sql.read5000 | 0 | - | - |
| T -> X | improvement | p50_us | sql.tx1 | 0 | - | - |
| T -> X | improvement | p50_us | sql.update1 | 0 | - | - |
| T -> X | improvement | p50_us | vec.sql | 0 | - | - |
| T -> X | improvement | p95_us | cy.bulk | 0 | - | - |
| T -> X | improvement | p95_us | cy.read1 | 0 | - | - |
| T -> X | improvement | p95_us | cy.read100 | 0 | - | - |
| T -> X | improvement | p95_us | ndjson.read5000 | 0 | - | - |
| T -> X | improvement | p95_us | ping | 0 | - | - |
| T -> X | improvement | p95_us | sql.bulk | 0 | - | - |
| T -> X | improvement | p95_us | sql.ins200 | 0 | - | - |
| T -> X | improvement | p95_us | sql.noop | 0 | - | - |
| T -> X | improvement | p95_us | sql.read1 | 0 | - | - |
| T -> X | improvement | p95_us | sql.read100 | 0 | - | - |
| T -> X | improvement | p95_us | sql.read5000 | 0 | - | - |
| T -> X | improvement | p95_us | sql.tx1 | 0 | - | - |
| T -> X | improvement | p95_us | sql.update1 | 0 | - | - |
| T -> X | improvement | p95_us | vec.sql | 0 | - | - |
| T -> X | improvement | p99_us | cy.bulk | 0 | - | - |
| T -> X | improvement | p99_us | cy.read1 | 0 | - | - |
| T -> X | improvement | p99_us | cy.read100 | 0 | - | - |
| T -> X | improvement | p99_us | ndjson.read5000 | 0 | - | - |
| T -> X | improvement | p99_us | ping | 0 | - | - |
| T -> X | improvement | p99_us | sql.bulk | 0 | - | - |
| T -> X | improvement | p99_us | sql.ins200 | 0 | - | - |
| T -> X | improvement | p99_us | sql.noop | 0 | - | - |
| T -> X | improvement | p99_us | sql.read1 | 0 | - | - |
| T -> X | improvement | p99_us | sql.read100 | 0 | - | - |
| T -> X | improvement | p99_us | sql.read5000 | 0 | - | - |
| T -> X | improvement | p99_us | sql.tx1 | 0 | - | - |
| T -> X | improvement | p99_us | sql.update1 | 0 | - | - |
| T -> X | improvement | p99_us | vec.sql | 0 | - | - |
| X -> Z | control | p50_us | cy.bulk | 1 | - | - |
| X -> Z | control | p50_us | cy.read1 | 1 | - | - |
| X -> Z | control | p50_us | cy.read100 | 1 | - | - |
| X -> Z | control | p50_us | ndjson.read5000 | 1 | - | - |
| X -> Z | control | p50_us | ping | 1 | - | - |
| X -> Z | control | p50_us | sql.bulk | 1 | - | - |
| X -> Z | control | p50_us | sql.ins200 | 1 | - | - |
| X -> Z | control | p50_us | sql.noop | 1 | - | - |
| X -> Z | control | p50_us | sql.read1 | 1 | - | - |
| X -> Z | control | p50_us | sql.read100 | 1 | - | - |
| X -> Z | control | p50_us | sql.read5000 | 1 | - | - |
| X -> Z | control | p50_us | sql.tx1 | 1 | - | - |
| X -> Z | control | p50_us | sql.update1 | 1 | - | - |
| X -> Z | control | p50_us | vec.sql | 1 | - | - |

Gating figures at a glance, p50 (generated from the table above): op | T/L (gating) | X/L (reference) | X/T (improvement) | Z/X (control)
- sql.read1 | - | - | - | -
- cy.read1 | - | - | - | -
- sql.read100 | - | - | - | -
- sql.update1 | - | - | - | -
- sql.tx1 | - | - | - | -

Ops that failed (arm, op): none

Ops not offered by the arm's client (NA): none

Peak RSS of the timed phase (median over runs after round 0, MiB, VmHWM reset at the start; info figure, DECISIONS #240 point 11): {"L": 55.3, "T": 77.1, "X": 92.6, "Z": 93.6}
