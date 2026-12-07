# ab.py score: native insert_many, library-side pause of the cyclic collector (PR 240) vs main, 1,000,000 dict rows in slices of 100,000

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (time) or smaller (peak RSS). Z rows = the A/A control (A again). Roles: gating = docs_insert_s (inside the insert_many calls) and docs_load_s (whole loop, rows built too); trade-off gate = peak RSS; control = ctl_insert_s (a load whose caller already disabled the collector); reported = ctl_load_s.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 240) | docs_insert_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 240) | docs_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 240) | docs_peak_rss_mib | trade-off gate | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 240) | ctl_insert_s | control | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 240) | ctl_load_s | reported | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | docs_insert_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | docs_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | docs_peak_rss_mib | trade-off gate | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_insert_s | control | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_load_s | reported | 1 | - | - | too few clean pairs (need >= 7) |

## Raw medians per arm (rounds >= 1; min-max in brackets; the docs_gc_* figures are informational: the mechanism reading)

| arm | runs | insert s | load s | peak RSS MiB | control insert s | Python GC s (all) | GC s inside insert_many | collections inside insert_many | GC s while building rows |
|---|---|---|---|---|---|---|---|---|---|
| A | 1 | 2.06 [2.06-2.06] | 2.59 [2.59-2.59] | 417 [417-417] | 0.97 [0.97-0.97] | 0.205 [0.205-0.205] | 0.000 [0.000-0.000] | 0 [0-0] | 0.205 [0.205-0.205] |
| B | 1 | 2.09 [2.09-2.09] | 2.59 [2.59-2.59] | 417 [417-417] | 0.96 [0.96-0.96] | 0.219 [0.219-0.219] | 0.000 [0.000-0.000] | 0 [0-0] | 0.219 [0.219-0.219] |
| Z | 1 | 2.09 [2.09-2.09] | 2.60 [2.60-2.60] | 417 [417-417] | 0.97 [0.97-0.97] | 0.226 [0.226-0.226] | 0.000 [0.000-0.000] | 0 [0-0] | 0.226 [0.226-0.226] |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP only if (1) docs_insert_s CI upper end <= 0.95, (2) docs_load_s CI upper end <= 1.00, (3) docs_peak_rss_mib CI upper end <= 1.10, (4) the control ctl_insert_s CI within [0.97, 1.03], (5) the mechanism is present (arm A's median collections inside insert_many >= 1); DROP if the insert or load CI lower end > 1.00 or the RSS CI lower end > 1.10; otherwise GRAY (final, no rerun). INVALID or WEAK: nothing is reported.

| gate | figure | CI | result |
|---|---|---|---|
| 1 | docs_insert_s | - (1 pairs) | FAIL |
| 2 | docs_load_s | - (1 pairs) | FAIL |
| 3 | docs_peak_rss_mib | - (1 pairs) | FAIL |
| 4 | ctl_insert_s (control) | - (1 pairs) | FAIL |
| 5 | collections inside insert_many on A (median [min-max]) | 0 [0-0] | FAIL |
| A/A | Z/A on docs_insert_s, docs_load_s, ctl_insert_s | -; -; - | NOT clean |

**Verdict: GRAY**; action: do not ship: speed is the only motive (DECISIONS #239), the default stays, close the PR; GRAY is final (not reportable while WEAK)

**Result: WEAK, not reportable (A/A control (docs_insert_s): 1 clean pairs (need 10); A/A control (docs_load_s): 1 clean pairs (need 10); A/A control (ctl_insert_s): 1 clean pairs (need 10); PR 240 docs_insert_s: 1 clean pairs (need 10); PR 240 docs_load_s: 1 clean pairs (need 10); PR 240 docs_peak_rss_mib: 1 clean pairs (need 10); PR 240 ctl_insert_s: 1 clean pairs (need 10)).**
