# ab.py score: native insert_many, library-side pause of the cyclic collector (PR 240) vs main, 1,000,000 dict rows in slices of 100,000

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (time) or smaller (peak RSS). Z rows = the A/A control (A again). Roles: gating = docs_insert_s (inside the insert_many calls) and docs_load_s (whole loop, rows built too); trade-off gate = peak RSS; control = ctl_insert_s (a load whose caller already disabled the collector); reported = ctl_load_s.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 240) | docs_insert_s | gating | 11 | 1.000 | [0.997, 1.005] | no detectable difference |
| B (PR 240) | docs_load_s | gating | 11 | 1.001 | [0.998, 1.004] | no detectable difference |
| B (PR 240) | docs_peak_rss_mib | trade-off gate | 11 | 0.998 | [0.995, 1.000] | no detectable difference |
| B (PR 240) | ctl_insert_s | control | 11 | 1.003 | [0.993, 1.007] | no detectable difference |
| B (PR 240) | ctl_load_s | reported | 11 | 1.003 | [0.995, 1.006] | no detectable difference |
| Z (A/A) | docs_insert_s | gating | 12 | 1.001 | [1.000, 1.003] | B worse by 0 to 0 percent |
| Z (A/A) | docs_load_s | gating | 12 | 1.001 | [0.998, 1.002] | no detectable difference |
| Z (A/A) | docs_peak_rss_mib | trade-off gate | 12 | 1.000 | [0.999, 1.001] | no detectable difference |
| Z (A/A) | ctl_insert_s | control | 12 | 0.997 | [0.993, 1.001] | no detectable difference |
| Z (A/A) | ctl_load_s | reported | 12 | 0.998 | [0.993, 1.003] | no detectable difference |

## Raw medians per arm (rounds >= 1; min-max in brackets; the docs_gc_* figures are informational: the mechanism reading)

| arm | runs | insert s | load s | peak RSS MiB | control insert s | Python GC s (all) | GC s inside insert_many | collections inside insert_many | GC s while building rows |
|---|---|---|---|---|---|---|---|---|---|
| A | 14 | 10.49 [10.39-10.57] | 13.57 [13.45-13.63] | 1025 [1023-1041] | 3.92 [3.89-3.98] | 1.734 [1.707-1.753] | 0.000 [0.000-0.000] | 0 [0-0] | 1.734 [1.707-1.753] |
| B | 14 | 10.50 [10.43-10.88] | 13.58 [13.46-14.04] | 1024 [1020-1026] | 3.92 [3.87-4.12] | 1.735 [1.713-1.786] | 0.000 [0.000-0.000] | 0 [0-0] | 1.735 [1.713-1.786] |
| Z | 14 | 10.50 [10.42-10.68] | 13.58 [13.44-13.77] | 1025 [1022-1028] | 3.91 [3.88-3.99] | 1.734 [1.717-1.768] | 0.000 [0.000-0.000] | 0 [0-0] | 1.734 [1.717-1.768] |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP only if (1) docs_insert_s CI upper end <= 0.95, (2) docs_load_s CI upper end <= 1.00, (3) docs_peak_rss_mib CI upper end <= 1.10, (4) the control ctl_insert_s CI within [0.97, 1.03], (5) the mechanism is present (arm A's median collections inside insert_many >= 1); DROP if the insert or load CI lower end > 1.00 or the RSS CI lower end > 1.10; otherwise GRAY (final, no rerun). INVALID or WEAK: nothing is reported.

| gate | figure | CI | result |
|---|---|---|---|
| 1 | docs_insert_s | [0.997, 1.005] (11 pairs) | FAIL |
| 2 | docs_load_s | [0.998, 1.004] (11 pairs) | FAIL |
| 3 | docs_peak_rss_mib | [0.995, 1.000] (11 pairs) | pass |
| 4 | ctl_insert_s (control) | [0.993, 1.007] (11 pairs) | pass |
| 5 | collections inside insert_many on A (median [min-max]) | 0 [0-0] | FAIL |
| A/A | Z/A on docs_insert_s, docs_load_s, ctl_insert_s | [1.000, 1.003]; [0.998, 1.002]; [0.993, 1.001] | clean |

**Verdict: GRAY** (no effect: the insert and load CIs lie inside the equivalence band [0.97, 1.03]) (mechanism absent: no collection runs inside the native call, so a pause cannot act); action: do not ship: speed is the only motive (DECISIONS #239), the default stays, close the PR; GRAY is final

**Result: ok (every gating, RSS and control figure has >= 10 clean pairs, the widths are within the rule, the A/A control is clean).**
