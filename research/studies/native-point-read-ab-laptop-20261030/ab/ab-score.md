# ab.py score: the call path of a native point read, the matched native wheel against it + the PR's Python files

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation). The Z rows are the A/A control (A again). point = decides the verdict; guard = must not get slower.

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B (PR) / A | sql_by_id_first_us | point | 12 | 0.885 | [0.874, 0.890] | B better by 11 to 13 percent |
| B (PR) / A | lookup_by_key_us | guard | 12 | 0.962 | [0.954, 0.966] | B better by 3 to 5 percent |
| B (PR) / A | range_1000_rows_us | guard | 12 | 1.000 | [0.998, 1.003] | no detectable difference |
| B (PR) / A | cypher_2hop_count_us | guard | 12 | 0.987 | [0.930, 0.997] | B better by 0 to 7 percent |
| Z (A again) / A: A/A | sql_by_id_first_us | point | 12 | 0.997 | [0.990, 1.003] | no detectable difference |
| Z (A again) / A: A/A | lookup_by_key_us | guard | 12 | 0.999 | [0.994, 1.004] | no detectable difference |
| Z (A again) / A: A/A | range_1000_rows_us | guard | 12 | 1.000 | [0.997, 1.004] | no detectable difference |
| Z (A again) / A: A/A | cypher_2hop_count_us | guard | 12 | 0.996 | [0.925, 1.011] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP when sql_by_id_first_us has a B/A upper CI end < 0.95, no figure has a B/A lower CI end > 1.03, the A/A control is clean on all four figures (>= 10 clean pairs, CI contains 1.00) and there is no COLLISION. Otherwise DO NOT SHIP; a weak result is rerun, never reported.

- VERDICT: **SHIP**

**Result: ok (all four B/A figures have >= 10 clean pairs and CI width <= 0.10, all A/A controls are clean).**
