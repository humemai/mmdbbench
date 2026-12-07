### ablations
| arm (JVM, docs 2M rows, one client) | young GCs | copied GB | copied per GC MB | age 1 / age 2 / age 3-15 MB (GCs 20-60) |
|---|---|---|---|---|
| base (eden 48 MB, survivor 48 MB, threshold 15) | 342 | 7.37 | 23.1 | 11.6 / 1.0 / 9.3 |
| txPageSlotMerge=false | 330 | 6.93 | 21.8 | 11.9 / 1.0 / 10.6 |
| page cache 4 MB (maxPageRAM=4) | 351 | 6.44 | 19.3 | 12.3 / 1.8 / 1.7 |
| no UNIQUE index on id | 77 | 1.83 | 25.9 | 7.5 / 1.9 / 13.3 |
| no index, no slot merge | 67 | 1.74 | 27.0 | 5.6 / 2.1 / 17.1 |
| no index, cache 4 MB | 77 | 1.05 | 14.8 | 7.7 / 1.9 / 3.8 |

### young sizes
| arm | young GCs | copied GB | copied per GC MB |
|---|---|---|---|
| Xmn2730m (native max young), docs | 8 | 0.96 | 131.1 |
| Xmn2730m (native max young), graph | 2 | 1.32 | 677.6 |
| Xmn512m, docs | 40 | 1.28 | 31.6 |
| Xmn512m, graph | 13 | 2.18 | 187.7 |
| native-like eden 48 MB, docs | 342 | 7.37 | 23.1 |
| native-like eden 48 MB, graph | 112 | 5.32 | 52.0 |

### native
| arm (native dev1, 1 thread, 3M docs, 1M vertices, 3M edges) | phase | young GCs | eden MB | copied GB | copied per GC MB | young GC s |
|---|---|---|---|---|---|---|
| default (bucket 64K, index 256K) | docs | 652 | 48 | 10.51 | 16.3 | 10.7 |
| default (bucket 64K, index 256K) | graph | 273 | 45 | 16.37 | 20.8 | 11.5 |
| bucketDefaultPageSize=262144 | docs | 615 | 48 | 11.97 | 19.8 | 10.3 |
| bucketDefaultPageSize=262144 | graph | 266 | 51 | 17.80 | 29.0 | 10.2 |
| indexDefaultPageSize=65536 | docs | 787 | 48 | 13.08 | 16.5 | 11.7 |
| indexDefaultPageSize=65536 | graph | 321 | 42 | 17.64 | 19.5 | 11.9 |

### docs survivors
docs-begin -> docs-end: 2999 MB net new in heap
| class | count | MB | % | avg B |
|---|---|---|---|---|
| [B | 7933220 | 785.9 | 26.2 | 103 |
| java.util.LinkedHashMap$Entry | 9963722 | 380.1 | 12.7 | 40 |
| [Ljava.util.HashMap$Node; | 3981211 | 352.4 | 11.7 | 92 |
| java.util.HashMap$Node | 7948283 | 242.6 | 8.1 | 32 |
| java.util.LinkedHashMap | 1989928 | 121.5 | 4.0 | 64 |
| java.nio.HeapByteBuffer | 2098240 | 112.1 | 3.7 | 56 |
| java.lang.Integer | 7253456 | 110.7 | 3.7 | 16 |
| java.util.HashMap | 1997963 | 91.5 | 3.0 | 48 |
| java.lang.String | 3958039 | 90.6 | 3.0 | 24 |
| com.arcadedb.database.Binary | 2091778 | 79.8 | 2.7 | 40 |
| com.arcadedb.database.MutableDocument | 1990000 | 75.9 | 2.5 | 40 |
| com.arcadedb.database.TransactionIndexContext$IndexKey | 1988000 | 75.8 | 2.5 | 40 |
| java.util.TreeMap$Entry | 1985476 | 75.7 | 2.5 | 40 |
| [J | 824 | 69.3 | 2.3 | 88217 |
| com.arcadedb.database.DatabaseRID | 2000602 | 61.1 | 2.0 | 32 |
| [Ljava.lang.Object; | 2101084 | 48.7 | 1.6 | 24 |

### graph survivors
graph-begin -> graph-end: 2267 MB net new in heap
| class | count | MB | % | avg B |
|---|---|---|---|---|
| [B | 5706818 | 540.0 | 23.8 | 99 |
| [Ljava.util.HashMap$Node; | 1799767 | 223.2 | 9.8 | 130 |
| java.util.HashMap$Node | 7091709 | 216.4 | 9.5 | 32 |
| java.nio.HeapByteBuffer | 3602680 | 192.4 | 8.5 | 56 |
| [J | 88868 | 147.1 | 6.5 | 1736 |
| com.arcadedb.database.Binary | 3602615 | 137.4 | 6.1 | 40 |
| com.arcadedb.database.RID | 5229923 | 119.7 | 5.3 | 24 |
| [I | -1290 | 98.1 | 4.3 | 102862696 |
| java.util.LinkedHashMap$Entry | 2281893 | 87.0 | 3.8 | 40 |
| java.util.LinkedHashMap | 1198537 | 73.2 | 3.2 | 64 |
| java.lang.Integer | 4444186 | 67.8 | 3.0 | 16 |
| com.arcadedb.graph.MutableVertex | 1198525 | 54.9 | 2.4 | 48 |

### graph vertices
graph-begin -> graph-vertices: 755 MB net new in heap
| class | count | MB | % | avg B |
|---|---|---|---|---|
| [Ljava.util.HashMap$Node; | 1198558 | 100.7 | 13.3 | 88 |
| [B | 1053455 | 93.4 | 12.4 | 92 |
| [J | 403 | 81.9 | 10.9 | 213173 |
| [I | -4228 | 67.2 | 8.9 | 70434280 |
| java.util.HashMap$Node | 1505062 | 45.9 | 6.1 | 32 |
| [Ljava.lang.Object; | 1288606 | 38.8 | 5.1 | 31 |
