# ab.py score: the call path of a native point read, the matched native wheel against it + the PR's Python files

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation). The Z rows are the A/A control (A again). point = decides the verdict; guard = must not get slower.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (PR) / A | sql_by_id_first_us | point | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR) / A | lookup_by_key_us | guard | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR) / A | range_1000_rows_us | guard | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR) / A | cypher_2hop_count_us | guard | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | sql_by_id_first_us | point | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | lookup_by_key_us | guard | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | range_1000_rows_us | guard | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A again) / A: A/A | cypher_2hop_count_us | guard | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP when sql_by_id_first_us has a B/A upper CI end < 0.95, no figure has a B/A lower CI end > 1.03, the A/A control is clean on all four figures (>= 10 clean pairs, CI contains 1.00) and there is no COLLISION. Otherwise DO NOT SHIP; a weak result is rerun, never reported.

- VERDICT: none, the result is WEAK (rerun)

**Result: WEAK, not reportable (B/A sql_by_id_first_us: 0 clean pairs (need 10); A/A sql_by_id_first_us: 0 clean pairs (need 10); B/A lookup_by_key_us: 0 clean pairs (need 10); A/A lookup_by_key_us: 0 clean pairs (need 10); B/A range_1000_rows_us: 0 clean pairs (need 10); A/A range_1000_rows_us: 0 clean pairs (need 10); B/A cypher_2hop_count_us: 0 clean pairs (need 10); A/A cypher_2hop_count_us: 0 clean pairs (need 10)).**
