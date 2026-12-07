# ab.py score: PR 194 ea2b429 against main 8031fe7 (reads and save())

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation; select10k and proj10k: per query of 10,000 rows; save: per lookup + modify + set + save). The Z rows are the A/A control (A again). record = reads of record rows; control = projection rows; save = save() of a saved record.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_rid_small_us | record | 10 | 1.002 | [0.999, 1.007] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_key_small_us | record | 10 | 1.004 | [0.987, 1.007] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | first_small_us | record | 10 | 0.998 | [0.992, 1.005] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | select10k_small_us | record | 10 | 0.999 | [0.995, 1.004] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | expand2_small_us | record | 10 | 1.002 | [0.985, 1.008] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | cypher2_small_us | record | 10 | 0.995 | [0.985, 1.008] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_rid_medium_us | record | 10 | 1.002 | [0.997, 1.005] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_key_medium_us | record | 10 | 0.999 | [0.992, 1.002] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | first_medium_us | record | 10 | 1.001 | [0.988, 1.008] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | select10k_medium_us | record | 10 | 0.999 | [0.994, 1.003] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | expand2_medium_us | record | 10 | 1.003 | [0.970, 1.043] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | cypher2_medium_us | record | 10 | 0.996 | [0.980, 1.007] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | proj10k_small_us | control | 10 | 0.998 | [0.994, 1.007] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | proj10k_medium_us | control | 10 | 0.991 | [0.975, 1.017] | no detectable difference |
| B (PR 194 ea2b429) / A (main 8031fe7) | save_small_us | save | 10 | 1.241 | [1.239, 1.244] | B worse by 24 to 24 percent |
| B (PR 194 ea2b429) / A (main 8031fe7) | save_medium_us | save | 10 | 1.426 | [1.412, 1.437] | B worse by 41 to 44 percent |
| Z (A again) / A: A/A | lookup_rid_small_us | record | 10 | 1.004 | [0.995, 1.007] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_small_us | record | 10 | 0.997 | [0.995, 1.008] | no detectable difference |
| Z (A again) / A: A/A | first_small_us | record | 10 | 1.002 | [0.995, 1.006] | no detectable difference |
| Z (A again) / A: A/A | select10k_small_us | record | 10 | 0.998 | [0.993, 1.004] | no detectable difference |
| Z (A again) / A: A/A | expand2_small_us | record | 10 | 0.996 | [0.981, 1.009] | no detectable difference |
| Z (A again) / A: A/A | cypher2_small_us | record | 10 | 0.988 | [0.977, 0.996] | B better by 0 to 2 percent |
| Z (A again) / A: A/A | lookup_rid_medium_us | record | 10 | 1.004 | [1.000, 1.008] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_medium_us | record | 10 | 1.001 | [0.997, 1.004] | no detectable difference |
| Z (A again) / A: A/A | first_medium_us | record | 10 | 0.999 | [0.996, 1.004] | no detectable difference |
| Z (A again) / A: A/A | select10k_medium_us | record | 10 | 0.995 | [0.991, 1.002] | no detectable difference |
| Z (A again) / A: A/A | expand2_medium_us | record | 10 | 1.004 | [0.958, 1.037] | no detectable difference |
| Z (A again) / A: A/A | cypher2_medium_us | record | 10 | 0.991 | [0.979, 1.002] | no detectable difference |
| Z (A again) / A: A/A | proj10k_small_us | control | 10 | 0.997 | [0.993, 1.002] | no detectable difference |
| Z (A again) / A: A/A | proj10k_medium_us | control | 10 | 0.985 | [0.970, 1.000] | no detectable difference |
| Z (A again) / A: A/A | save_small_us | save | 10 | 1.000 | [0.998, 1.003] | no detectable difference |
| Z (A again) / A: A/A | save_medium_us | save | 10 | 0.999 | [0.994, 1.008] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): reads: SHIP when every record figure has median B/A <= 1.03 and a CI upper end < 1.05 and no control moved (CI inside [0.97, 1.03]); REDESIGN when a record figure has a CI lower end > 1.05; GRAY otherwise (rerun on mini or to the cap, then the median decides); save path: ACCEPTABLE when both save figures have median B/A <= 1.5 and a CI upper end < 1.6, otherwise GRAY (the PR stays draft, the save cost is discussed on it before any merge); a weak result is rerun, never reported.

- VERDICT: reads **SHIP**; save path **ACCEPTABLE**

**Result: ok (all 16 B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).**
