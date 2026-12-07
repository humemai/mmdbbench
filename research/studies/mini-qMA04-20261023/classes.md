| set | REAL-SLOWER | REAL-FASTER | FLAT | RERUN-sig | RERUN |
|---|---|---|---|---|---|
| sw-cypherindexedcount-jdk21 | 1 | 0 | 3 | 0 | 1 |
| sw-cypherindexedcount-jdk25 | 0 | 1 | 2 | 0 | 2 |
| sw-cypherpointlookupparams-jdk25 | 0 | 0 | 0 | 0 | 8 |
| sw-gavlifecycle-jdk25 | 0 | 2 | 4 | 5 | 55 |
| sw-gavlsqbshape-jdk25 | 0 | 0 | 0 | 0 | 12 |
| sw-gavplancache-jdk25 | 0 | 0 | 4 | 1 | 22 |
| sw-lsqbq4q7-jdk21-canon | 0 | 0 | 1 | 2 | 7 |
| sw-lsqbq4q7-jdk25 | 0 | 0 | 0 | 1 | 9 |
| sw-minmaxsql-jdk21 | 1 | 0 | 2 | 1 | 14 |
| sw-minmaxsql-jdk25 | 2 | 0 | 2 | 2 | 12 |
| sw-traversecost-jdk25 | 3 | 0 | 5 | 0 | 1 |
| sw-tsfieldpredicate-jdk25 | 0 | 0 | 2 | 2 | 5 |
| sw-tslastpoint-jdk25 | 0 | 0 | 1 | 0 | 3 |

REAL-SLOWER
| set | figure | pairs | ratio | CI |
|---|---|---|---|---|
| sw-cypherindexedcount-jdk21 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 1.100 | [1.040, 1.127] |
| sw-minmaxsql-jdk21 | `('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.098 | [1.071, 1.148] |
| sw-minmaxsql-jdk25 | `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.041 | [1.007, 1.058] |
| sw-minmaxsql-jdk25 | `('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.033 | [1.007, 1.050] |
| sw-traversecost-jdk25 | `('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms')` | 11 | 1.351 | [1.330, 1.380] |
| sw-traversecost-jdk25 | `('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 11 | 1.033 | [1.012, 1.053] |
| sw-traversecost-jdk25 | `('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 11 | 1.030 | [1.016, 1.041] |

REAL-FASTER
| set | figure | pairs | ratio | CI |
|---|---|---|---|---|
| sw-cypherindexedcount-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 0.971 | [0.946, 0.996] |
| sw-gavlifecycle-jdk25 | `('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second ` | 16 | 0.946 | [0.888, 0.973] |
| sw-gavlifecycle-jdk25 | `('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second ` | 16 | 0.927 | [0.902, 0.975] |

RERUN-sig-slower
| set | figure | pairs | ratio | CI |
|---|---|---|---|---|
| sw-gavplancache-jdk25 | `('RESULT query only after READY: view READY, <N> warm runs <N> ms <N> ms <N> ms #0', 2, 'ms')` | 16 | 1.167 | [1.063, 1.781] |
| sw-lsqbq4q7-jdk21-canon | `('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms')` | 10 | 1.582 | [1.172, 2.056] |
| sw-minmaxsql-jdk21 | `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.061 | [1.002, 1.161] |
| sw-minmaxsql-jdk25 | `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.118 | [1.052, 1.220] |

RERUN-sig-faster
| set | figure | pairs | ratio | CI |
|---|---|---|---|---|
| sw-gavlifecycle-jdk25 | `('RESULT OFF reopened again status at check BUILDING READY after <N> ms | answer ok | first <N> ms, second <N>` | 16 | 0.942 | [0.766, 0.988] |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated after reopen status at check READY READY after <N> ms | answer ok | first <N> ms,` | 16 | 0.413 | [0.324, 0.736] |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated after reopen status at check READY READY after <N> ms | answer ok | first <N> ms,` | 16 | 0.477 | [0.430, 0.710] |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated status at check READY READY after <N> ms | answer ok | first <N> ms, second <N> m` | 16 | 0.277 | [0.258, 0.372] |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated status at check READY READY after <N> ms | answer ok | first <N> ms, second <N> m` | 16 | 0.507 | [0.356, 0.545] |
| sw-lsqbq4q7-jdk21-canon | `('q<N> n=<N> median <N> ms min <N> ms #1', 0, 'ms')` | 10 | 0.928 | [0.852, 0.990] |
| sw-lsqbq4q7-jdk25 | `('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms')` | 10 | 0.914 | [0.880, 0.997] |
| sw-minmaxsql-jdk25 | `('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.790 | [0.667, 0.917] |
| sw-tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <` | 11 | 0.616 | [0.598, 0.840] |
| sw-tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <` | 11 | 0.616 | [0.598, 0.840] |
