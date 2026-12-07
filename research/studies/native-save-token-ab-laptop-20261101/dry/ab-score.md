# ab.py score: what the token of every record row costs on a read, the native wheel of aabcbb1 against the native wheel of main dd45b53947

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation; select10k and proj10k: per query of 10,000 rows). The Z rows are the A/A control (A again). record = reads whose rows carry the token; control = projection, no token.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (aabcbb1) / A (main) | lookup_rid_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | lookup_key_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | first_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | select10k_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | expand2_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | cypher2_small_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | lookup_rid_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | lookup_key_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | first_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | select10k_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | expand2_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | cypher2_medium_us | record | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | proj10k_small_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| B (aabcbb1) / A (main) | proj10k_medium_us | control | 0 | - | - | too few clean pairs (need >= 7) |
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

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP when every record figure has median B/A <= 1.03 and a CI upper end < 1.05 and no control moved (CI inside [0.97, 1.03]); REDESIGN (token computed lazily) when a record figure has a CI lower end > 1.05; GRAY otherwise (not shipped as is: rerun on mini or to the cap, then the median decides); a weak result is rerun, never reported.

- VERDICT: none, the result is WEAK (rerun)

**Result: WEAK, not reportable (B/A lookup_rid_small_us: 0 clean pairs (need 10); A/A lookup_rid_small_us: 0 clean pairs (need 10); B/A lookup_key_small_us: 0 clean pairs (need 10); A/A lookup_key_small_us: 0 clean pairs (need 10); B/A first_small_us: 0 clean pairs (need 10); A/A first_small_us: 0 clean pairs (need 10); B/A select10k_small_us: 0 clean pairs (need 10); A/A select10k_small_us: 0 clean pairs (need 10); B/A expand2_small_us: 0 clean pairs (need 10); A/A expand2_small_us: 0 clean pairs (need 10); B/A cypher2_small_us: 0 clean pairs (need 10); A/A cypher2_small_us: 0 clean pairs (need 10); B/A lookup_rid_medium_us: 0 clean pairs (need 10); A/A lookup_rid_medium_us: 0 clean pairs (need 10); B/A lookup_key_medium_us: 0 clean pairs (need 10); A/A lookup_key_medium_us: 0 clean pairs (need 10); B/A first_medium_us: 0 clean pairs (need 10); A/A first_medium_us: 0 clean pairs (need 10); B/A select10k_medium_us: 0 clean pairs (need 10); A/A select10k_medium_us: 0 clean pairs (need 10); B/A expand2_medium_us: 0 clean pairs (need 10); A/A expand2_medium_us: 0 clean pairs (need 10); B/A cypher2_medium_us: 0 clean pairs (need 10); A/A cypher2_medium_us: 0 clean pairs (need 10); B/A proj10k_small_us: 0 clean pairs (need 10); A/A proj10k_small_us: 0 clean pairs (need 10); B/A proj10k_medium_us: 0 clean pairs (need 10); A/A proj10k_medium_us: 0 clean pairs (need 10)).**
