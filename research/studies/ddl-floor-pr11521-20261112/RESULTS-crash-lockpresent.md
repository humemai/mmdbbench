# Damage-simulation rows split by whether the lock file was present at the reopen (derived from raw-crash/*.jsonl by script)

| JDK | arm | mode | runs | lock present at reopen | of those, whole copy after the reopen | lock already deleted (clean close, or a kill after the deletion) | of those, whole copy after the reopen |
|---|---|---|---|---|---|---|---|
| 25 | head | barrier-pl | 20 | 20 | 20 | 0 | 0 |
| 25 | head | close-pl | 20 | 13 | 13 | 7 | 0 |
| 25 | base | barrier-pl | 20 | 20 | 0 | 0 | 0 |
| 25 | base | close-pl | 20 | 9 | 0 | 11 | 0 |
| 21 | head | barrier-pl | 20 | 20 | 20 | 0 | 0 |
| 21 | head | close-pl | 20 | 9 | 9 | 11 | 0 |
| 21 | base | barrier-pl | 20 | 20 | 0 | 0 | 0 |
| 21 | base | close-pl | 20 | 12 | 0 | 8 | 0 |
