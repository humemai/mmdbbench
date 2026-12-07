# ab.py score: what the token of every record row costs on a read, the native wheel of aabcbb1 against the native wheel of main dd45b53947

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation; select10k and proj10k: per query of 10,000 rows). The Z rows are the A/A control (A again). record = reads whose rows carry the token; control = projection, no token.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (aabcbb1) / A (main) | lookup_rid_small_us | record | 26 | 1.033 | [1.027, 1.037] | B worse by 3 to 4 percent |
| B (aabcbb1) / A (main) | lookup_key_small_us | record | 26 | 1.049 | [1.047, 1.055] | B worse by 5 to 5 percent |
| B (aabcbb1) / A (main) | first_small_us | record | 26 | 1.014 | [1.009, 1.017] | B worse by 1 to 2 percent |
| B (aabcbb1) / A (main) | select10k_small_us | record | 26 | 1.078 | [1.075, 1.079] | B worse by 8 to 8 percent |
| B (aabcbb1) / A (main) | expand2_small_us | record | 26 | 1.065 | [1.050, 1.079] | B worse by 5 to 8 percent |
| B (aabcbb1) / A (main) | cypher2_small_us | record | 26 | 1.026 | [1.019, 1.030] | B worse by 2 to 3 percent |
| B (aabcbb1) / A (main) | lookup_rid_medium_us | record | 26 | 1.071 | [1.063, 1.075] | B worse by 6 to 8 percent |
| B (aabcbb1) / A (main) | lookup_key_medium_us | record | 26 | 1.011 | [1.010, 1.013] | B worse by 1 to 1 percent |
| B (aabcbb1) / A (main) | first_medium_us | record | 26 | 1.058 | [1.055, 1.060] | B worse by 5 to 6 percent |
| B (aabcbb1) / A (main) | select10k_medium_us | record | 26 | 1.050 | [1.048, 1.053] | B worse by 5 to 5 percent |
| B (aabcbb1) / A (main) | expand2_medium_us | record | 26 | 1.088 | [1.054, 1.158] | B worse by 5 to 16 percent |
| B (aabcbb1) / A (main) | cypher2_medium_us | record | 26 | 1.063 | [1.053, 1.071] | B worse by 5 to 7 percent |
| B (aabcbb1) / A (main) | proj10k_small_us | control | 26 | 1.001 | [0.997, 1.003] | no detectable difference |
| B (aabcbb1) / A (main) | proj10k_medium_us | control | 26 | 0.990 | [0.984, 1.002] | no detectable difference |
| Z (A again) / A: A/A | lookup_rid_small_us | record | 27 | 0.995 | [0.990, 1.002] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_small_us | record | 27 | 0.997 | [0.995, 1.003] | no detectable difference |
| Z (A again) / A: A/A | first_small_us | record | 27 | 0.999 | [0.997, 1.003] | no detectable difference |
| Z (A again) / A: A/A | select10k_small_us | record | 27 | 1.000 | [0.996, 1.001] | no detectable difference |
| Z (A again) / A: A/A | expand2_small_us | record | 27 | 0.993 | [0.987, 1.007] | no detectable difference |
| Z (A again) / A: A/A | cypher2_small_us | record | 27 | 1.001 | [0.987, 1.008] | no detectable difference |
| Z (A again) / A: A/A | lookup_rid_medium_us | record | 27 | 1.000 | [0.996, 1.003] | no detectable difference |
| Z (A again) / A: A/A | lookup_key_medium_us | record | 27 | 0.999 | [0.998, 1.001] | no detectable difference |
| Z (A again) / A: A/A | first_medium_us | record | 27 | 0.999 | [0.993, 1.004] | no detectable difference |
| Z (A again) / A: A/A | select10k_medium_us | record | 27 | 0.998 | [0.995, 1.002] | no detectable difference |
| Z (A again) / A: A/A | expand2_medium_us | record | 27 | 1.004 | [0.992, 1.032] | no detectable difference |
| Z (A again) / A: A/A | cypher2_medium_us | record | 27 | 0.996 | [0.982, 1.002] | no detectable difference |
| Z (A again) / A: A/A | proj10k_small_us | control | 27 | 1.002 | [0.999, 1.004] | no detectable difference |
| Z (A again) / A: A/A | proj10k_medium_us | control | 27 | 1.003 | [0.984, 1.006] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP when every record figure has median B/A <= 1.03 and a CI upper end < 1.05 and no control moved (CI inside [0.97, 1.03]); REDESIGN (token computed lazily) when a record figure has a CI lower end > 1.05; GRAY otherwise (not shipped as is: rerun on mini or to the cap, then the median decides); a weak result is rerun, never reported.

- VERDICT: none, the result is WEAK (rerun)

**Result: WEAK, not reportable (B/A expand2_medium_us: CI wider than 0.08 ([1.054, 1.158])).**
