Verified on the merge, `bbc23b501f` (engine built from it), against `3d5e1a514c`, with HalloweenSmall from the issue. Temurin 25 with compact object headers and Temurin 21 give the same counts:

| statement | `3d5e1a514c` | `bbc23b501f` |
|---|---|---|
| `UPDATE V SET a = a + 10, b = b + 1 WHERE a BETWEEN 0 AND 1000`, 2,000 records | 50,601 updates, 991 records more than once | 1,001 updates, each record once |
| the same with `WHERE a < 1001` | 50,601 updates | 1,001 updates, each once |
| 20,000 records, `WHERE a BETWEEN 0 AND 10000` | 5,006,001 updates in 208 s | 10,001 updates in 0.8 to 0.9 s, each once |

Thank you, also for documenting the `RETURN BEFORE`/`RETURN AFTER` order on the `UPDATE` page.
