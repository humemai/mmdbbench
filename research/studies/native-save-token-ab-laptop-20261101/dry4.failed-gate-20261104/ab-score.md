# ab.py score: PR 194 ea2b429 against main 8031fe7 (reads and save())

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation; select10k and proj10k: per query of 10,000 rows; save: per lookup + modify + set + save). The Z rows are the A/A control (A again). record = reads of record rows; control = projection rows; save = save() of a saved record.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_rid_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_key_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | first_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | select10k_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | expand2_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | cypher2_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_rid_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | lookup_key_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | first_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | select10k_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | expand2_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | cypher2_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | proj10k_small_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | proj10k_medium_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | save_small_us | save | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 194 ea2b429) / A (main 8031fe7) | save_medium_us | save | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | lookup_rid_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | lookup_key_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | first_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | select10k_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | expand2_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | cypher2_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | lookup_rid_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | lookup_key_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | first_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | select10k_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | expand2_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | cypher2_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | proj10k_small_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | proj10k_medium_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | save_small_us | save | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | save_medium_us | save | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): reads: SHIP when every record figure has median B/A <= 1.03 and a CI upper end < 1.05 and no control moved (CI inside [0.97, 1.03]); REDESIGN when a record figure has a CI lower end > 1.05; GRAY otherwise (rerun on mini or to the cap, then the median decides); save path: ACCEPTABLE when both save figures have median B/A <= 1.5 and a CI upper end < 1.6, otherwise GRAY (the PR stays draft, the save cost is discussed on it before any merge); a weak result is rerun, never reported.

- VERDICT: none, the result is WEAK (rerun)

**Result: WEAK, not reportable (B/A lookup_rid_small_us: 0 clean pairs (need 10); A/A lookup_rid_small_us: 0 clean pairs (need 10); B/A lookup_key_small_us: 0 clean pairs (need 10); A/A lookup_key_small_us: 0 clean pairs (need 10); B/A first_small_us: 0 clean pairs (need 10); A/A first_small_us: 0 clean pairs (need 10); B/A select10k_small_us: 0 clean pairs (need 10); A/A select10k_small_us: 0 clean pairs (need 10); B/A expand2_small_us: 0 clean pairs (need 10); A/A expand2_small_us: 0 clean pairs (need 10); B/A cypher2_small_us: 0 clean pairs (need 10); A/A cypher2_small_us: 0 clean pairs (need 10); B/A lookup_rid_medium_us: 0 clean pairs (need 10); A/A lookup_rid_medium_us: 0 clean pairs (need 10); B/A lookup_key_medium_us: 0 clean pairs (need 10); A/A lookup_key_medium_us: 0 clean pairs (need 10); B/A first_medium_us: 0 clean pairs (need 10); A/A first_medium_us: 0 clean pairs (need 10); B/A select10k_medium_us: 0 clean pairs (need 10); A/A select10k_medium_us: 0 clean pairs (need 10); B/A expand2_medium_us: 0 clean pairs (need 10); A/A expand2_medium_us: 0 clean pairs (need 10); B/A cypher2_medium_us: 0 clean pairs (need 10); A/A cypher2_medium_us: 0 clean pairs (need 10); B/A proj10k_small_us: 0 clean pairs (need 10); A/A proj10k_small_us: 0 clean pairs (need 10); B/A proj10k_medium_us: 0 clean pairs (need 10); A/A proj10k_medium_us: 0 clean pairs (need 10); B/A save_small_us: 0 clean pairs (need 10); A/A save_small_us: 0 clean pairs (need 10); B/A save_medium_us: 0 clean pairs (need 10); A/A save_medium_us: 0 clean pairs (need 10)).**
