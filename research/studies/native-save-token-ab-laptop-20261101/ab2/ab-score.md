# ab.py score: PR 194 3492acb against main 87ecaf0 (reads and save())

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation; select10k and proj10k: per query of 10,000 rows; save: per lookup + modify + set + save). The Z rows are the A/A control (A again). record = reads of record rows; control = projection rows; save = save() of a saved record.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (PR 194 3492acb) / A (main 87ecaf0) | lookup_rid_small_us | record | 14 | 1.005 | [1.000, 1.010] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | lookup_key_small_us | record | 14 | 1.006 | [0.999, 1.008] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | first_small_us | record | 14 | 1.004 | [1.001, 1.007] | B worse by 0 to 1 percent |
| B (PR 194 3492acb) / A (main 87ecaf0) | select10k_small_us | record | 14 | 1.001 | [0.999, 1.004] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | expand2_small_us | record | 14 | 1.005 | [0.986, 1.013] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | cypher2_small_us | record | 14 | 0.999 | [0.978, 1.019] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | lookup_rid_medium_us | record | 14 | 1.004 | [1.001, 1.006] | B worse by 0 to 1 percent |
| B (PR 194 3492acb) / A (main 87ecaf0) | lookup_key_medium_us | record | 14 | 0.999 | [0.994, 1.000] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | first_medium_us | record | 14 | 1.001 | [0.999, 1.008] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | select10k_medium_us | record | 14 | 0.997 | [0.994, 1.000] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | expand2_medium_us | record | 14 | 1.006 | [0.944, 1.022] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | cypher2_medium_us | record | 14 | 1.004 | [0.995, 1.015] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | proj10k_small_us | control | 14 | 1.003 | [1.002, 1.006] | B worse by 0 to 1 percent |
| B (PR 194 3492acb) / A (main 87ecaf0) | proj10k_medium_us | control | 14 | 1.006 | [0.994, 1.010] | no detectable difference |
| B (PR 194 3492acb) / A (main 87ecaf0) | save_small_us | save | 14 | 1.273 | [1.268, 1.276] | B worse by 27 to 28 percent |
| B (PR 194 3492acb) / A (main 87ecaf0) | save_medium_us | save | 14 | 5.882 | [5.860, 5.938] | B worse by 486 to 494 percent |
| Z (A again) / A: A/A | lookup_rid_small_us | record | 13 | 1.001 | [0.999, 1.005] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_small_us | record | 13 | 1.000 | [0.996, 1.001] | no detectable difference |
| Z (A again) / A: A/A | first_small_us | record | 13 | 1.001 | [1.000, 1.004] | no detectable difference |
| Z (A again) / A: A/A | select10k_small_us | record | 13 | 0.999 | [0.997, 1.005] | no detectable difference |
| Z (A again) / A: A/A | expand2_small_us | record | 13 | 0.998 | [0.987, 1.004] | no detectable difference |
| Z (A again) / A: A/A | cypher2_small_us | record | 13 | 0.996 | [0.991, 1.020] | no detectable difference |
| Z (A again) / A: A/A | lookup_rid_medium_us | record | 13 | 1.004 | [0.997, 1.007] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_medium_us | record | 13 | 1.001 | [0.996, 1.002] | no detectable difference |
| Z (A again) / A: A/A | first_medium_us | record | 13 | 1.002 | [1.001, 1.002] | B worse by 0 to 0 percent |
| Z (A again) / A: A/A | select10k_medium_us | record | 13 | 1.002 | [0.999, 1.004] | no detectable difference |
| Z (A again) / A: A/A | expand2_medium_us | record | 13 | 0.976 | [0.945, 1.041] | no detectable difference |
| Z (A again) / A: A/A | cypher2_medium_us | record | 13 | 1.002 | [0.992, 1.015] | no detectable difference |
| Z (A again) / A: A/A | proj10k_small_us | control | 13 | 1.007 | [1.003, 1.009] | B worse by 0 to 1 percent |
| Z (A again) / A: A/A | proj10k_medium_us | control | 13 | 0.999 | [0.993, 1.004] | no detectable difference |
| Z (A again) / A: A/A | save_small_us | save | 13 | 1.000 | [0.996, 1.003] | no detectable difference |
| Z (A again) / A: A/A | save_medium_us | save | 13 | 0.998 | [0.992, 1.002] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): reads: SHIP when every record figure has median B/A <= 1.03 and a CI upper end < 1.05 and no control moved (CI inside [0.97, 1.03]); REDESIGN when a record figure has a CI lower end > 1.05; GRAY otherwise (rerun on mini or to the cap, then the median decides); save path: ACCEPTABLE when both save figures have median B/A <= 1.5 and a CI upper end < 1.6, otherwise GRAY (the PR stays draft, the save cost is discussed on it before any merge); a weak result is rerun, never reported.

- VERDICT: reads **SHIP**; save path **GRAY** (save_medium_us: median 5.882, CI [5.86, 5.938])

**Result: ok (all 16 B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).**
