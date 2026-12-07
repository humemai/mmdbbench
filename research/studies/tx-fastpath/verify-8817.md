Verified on the merge, `bbc23b501f` (engine built from it), against `3d5e1a514c`, the build this was filed on. Temurin 25 with compact object headers and Temurin 21 give the same answers:

| inside the transaction, 200,000 committed vertices | `3d5e1a514c` | `bbc23b501f` |
|---|---|---|
| TxRange, NOTUNIQUE and UNIQUE: `a BETWEEN 500 AND 509` | 0 of 10 | 10 of 10 |
| TxRange: `TypeIndex.range([500], [1009])` | 10 of 20 | 20 of 20 |
| TxFastPath: index reads equal to the scan | 14 wrong | all equal |
| GEOSPATIAL, 300,000 points, `geo.within` / `geo.intersects` with 1,000 new points | 14,877 of 15,877 | 15,877 of 15,877 |

After the commit every read was already right on both builds. Thank you.
