# ab.py score: PR 194 4023a03 against main 8031fe7 (reads and save())

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation; select10k and proj10k: per query of 10,000 rows; save: per lookup + modify + set + save). The Z rows are the A/A control (A again). record = reads of record rows; control = projection rows; save = save() of a saved record.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (PR 194 4023a03) / A (main 8031fe7) | lookup_rid_small_us | record | 12 | 1.001 | [0.996, 1.005] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | lookup_key_small_us | record | 12 | 0.998 | [0.992, 1.004] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | first_small_us | record | 12 | 0.999 | [0.995, 1.003] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | select10k_small_us | record | 12 | 1.003 | [1.000, 1.004] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | expand2_small_us | record | 12 | 1.006 | [0.997, 1.017] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | cypher2_small_us | record | 12 | 0.998 | [0.992, 1.019] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | lookup_rid_medium_us | record | 12 | 0.996 | [0.994, 0.999] | B better by 0 to 1 percent |
| B (PR 194 4023a03) / A (main 8031fe7) | lookup_key_medium_us | record | 12 | 0.997 | [0.993, 0.999] | B better by 0 to 1 percent |
| B (PR 194 4023a03) / A (main 8031fe7) | first_medium_us | record | 12 | 0.993 | [0.991, 0.999] | B better by 0 to 1 percent |
| B (PR 194 4023a03) / A (main 8031fe7) | select10k_medium_us | record | 12 | 0.996 | [0.991, 1.001] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | expand2_medium_us | record | 12 | 1.013 | [0.968, 1.033] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | cypher2_medium_us | record | 12 | 1.007 | [0.979, 1.031] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | proj10k_small_us | control | 12 | 0.998 | [0.992, 1.001] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | proj10k_medium_us | control | 12 | 1.006 | [0.993, 1.011] | no detectable difference |
| B (PR 194 4023a03) / A (main 8031fe7) | save_small_us | save | 12 | 1.306 | [1.305, 1.309] | B worse by 30 to 31 percent |
| B (PR 194 4023a03) / A (main 8031fe7) | save_medium_us | save | 12 | 1.649 | [1.635, 1.662] | B worse by 64 to 66 percent |
| Z (A again) / A: A/A | lookup_rid_small_us | record | 12 | 1.003 | [0.998, 1.006] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_small_us | record | 12 | 1.000 | [0.996, 1.010] | no detectable difference |
| Z (A again) / A: A/A | first_small_us | record | 12 | 1.001 | [0.998, 1.003] | no detectable difference |
| Z (A again) / A: A/A | select10k_small_us | record | 12 | 0.998 | [0.996, 1.005] | no detectable difference |
| Z (A again) / A: A/A | expand2_small_us | record | 12 | 1.007 | [1.001, 1.025] | B worse by 0 to 2 percent |
| Z (A again) / A: A/A | cypher2_small_us | record | 12 | 1.010 | [0.996, 1.023] | no detectable difference |
| Z (A again) / A: A/A | lookup_rid_medium_us | record | 12 | 1.001 | [0.995, 1.005] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_medium_us | record | 12 | 0.998 | [0.995, 1.001] | no detectable difference |
| Z (A again) / A: A/A | first_medium_us | record | 12 | 0.997 | [0.993, 1.003] | no detectable difference |
| Z (A again) / A: A/A | select10k_medium_us | record | 12 | 1.000 | [0.997, 1.005] | no detectable difference |
| Z (A again) / A: A/A | expand2_medium_us | record | 12 | 1.010 | [0.971, 1.043] | no detectable difference |
| Z (A again) / A: A/A | cypher2_medium_us | record | 12 | 1.004 | [0.998, 1.030] | no detectable difference |
| Z (A again) / A: A/A | proj10k_small_us | control | 12 | 0.999 | [0.992, 1.004] | no detectable difference |
| Z (A again) / A: A/A | proj10k_medium_us | control | 12 | 1.001 | [0.993, 1.008] | no detectable difference |
| Z (A again) / A: A/A | save_small_us | save | 12 | 1.000 | [0.999, 1.002] | no detectable difference |
| Z (A again) / A: A/A | save_medium_us | save | 12 | 0.994 | [0.990, 0.999] | B better by 0 to 1 percent |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): reads: SHIP when every record figure has median B/A <= 1.03 and a CI upper end < 1.05 and no control moved (CI inside [0.97, 1.03]); REDESIGN when a record figure has a CI lower end > 1.05; GRAY otherwise (rerun on mini or to the cap, then the median decides); save path: ACCEPTABLE when both save figures have median B/A <= 1.5 and a CI upper end < 1.6, otherwise GRAY (the PR stays draft, the save cost is discussed on it before any merge); a weak result is rerun, never reported.

- VERDICT: reads **SHIP**; save path **GRAY** (save_medium_us: median 1.649, CI [1.635, 1.662])

**Result: ok (all 16 B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).**
