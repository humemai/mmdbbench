| figure set | figures | clean pairs (min..max) | main worse | main better | no difference | too few pairs |
|---|---|---|---|---|---|---|
| sw-cypherindexedcount-jdk21 | 5 | 10..10 | 1 | 0 | 4 | 0 |
| sw-cypherindexedcount-jdk25 | 5 | 10..10 | 0 | 1 | 4 | 0 |
| sw-cypherpointlookupparams-jdk25 | 8 | 6..6 | 0 | 0 | 0 | 8 |
| sw-gavlifecycle-jdk25 | 66 | 0..16 | 0 | 7 | 23 | 36 |
| sw-gavlsqbshape-jdk25 | 12 | 8..8 | 2 | 0 | 10 | 0 |
| sw-gavplancache-jdk25 | 27 | 0..16 | 1 | 0 | 17 | 9 |
| sw-lsqbq4q7-jdk21 | 0 | 0..0 | 0 | 0 | 0 | 0 |
| sw-lsqbq4q7-jdk25 | 10 | 10..10 | 0 | 1 | 9 | 0 |
| sw-minmaxsql-jdk21 | 18 | 10..10 | 2 | 0 | 16 | 0 |
| sw-minmaxsql-jdk25 | 18 | 10..10 | 3 | 1 | 14 | 0 |
| sw-traversecost-jdk25 | 9 | 11..11 | 3 | 0 | 6 | 0 |
| sw-tsfieldpredicate-jdk25 | 9 | 11..11 | 0 | 2 | 7 | 0 |
| sw-tslastpoint-jdk25 | 4 | 10..10 | 0 | 0 | 4 | 0 |

Figures with an interval excluding 1.0 (ratio main/26.10.2; > 1 means main is slower; sw-lsqbq4q7-jdk21 shows 0 figures here, see SUMMARY.md (salvage)):
| figure set | figure | clean pairs | median ratio main/26.10.2 | 95% interval | verdict |
|---|---|---|---|---|---|
| sw-cypherindexedcount-jdk21 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 1.100 | [1.040, 1.127] | B worse by 4 to 13 percent |
| sw-cypherindexedcount-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 0.971 | [0.946, 0.996] | B better by 0 to 5 percent |
| sw-gavlifecycle-jdk25 | `('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: last-tx-id.bin(<N>K) data` | 16 | 0.946 | [0.888, 0.973] | B better by 3 to 11 percent |
| sw-gavlifecycle-jdk25 | `('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: last-tx-id.bin(<N>K) data` | 16 | 0.927 | [0.902, 0.975] | B better by 2 to 10 percent |
| sw-gavlifecycle-jdk25 | `('RESULT OFF reopened again status at check BUILDING READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: last-tx-id.bin(<N>K) databas` | 16 | 0.942 | [0.766, 0.988] | B better by 1 to 23 percent |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated after reopen status at check READY READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: last-tx-id.bin(<N` | 16 | 0.413 | [0.324, 0.736] | B better by 26 to 68 percent |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated after reopen status at check READY READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: last-tx-id.bin(<N` | 16 | 0.477 | [0.430, 0.710] | B better by 29 to 57 percent |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated status at check READY READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: database.lck(<N>K) #0', 1, 'ms` | 16 | 0.277 | [0.258, 0.372] | B better by 63 to 74 percent |
| sw-gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS mutated status at check READY READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: database.lck(<N>K) #0', 2, 'ms` | 16 | 0.507 | [0.356, 0.545] | B better by 46 to 64 percent |
| sw-gavlsqbshape-jdk25 | `('TIME gav+msg replyknows nogav <N> ms view <N> ms #0', 1, 'ms')` | 8 | 1.052 | [1.001, 1.122] | B worse by 0 to 12 percent |
| sw-gavlsqbshape-jdk25 | `('TIME gav+msg tagcreator nogav <N> ms view <N> ms #0', 1, 'ms')` | 8 | 1.079 | [1.020, 1.127] | B worse by 2 to 13 percent |
| sw-gavplancache-jdk25 | `('RESULT query only after READY: view READY, <N> warm runs <N> ms <N> ms <N> ms #0', 2, 'ms')` | 16 | 1.167 | [1.063, 1.781] | B worse by 6 to 78 percent |
| sw-lsqbq4q7-jdk25 | `('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms')` | 10 | 0.914 | [0.880, 0.997] | B better by 0 to 12 percent |
| sw-minmaxsql-jdk21 | `('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.098 | [1.071, 1.148] | B worse by 7 to 15 percent |
| sw-minmaxsql-jdk21 | `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.061 | [1.002, 1.161] | B worse by 0 to 16 percent |
| sw-minmaxsql-jdk25 | `('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.790 | [0.667, 0.917] | B better by 8 to 33 percent |
| sw-minmaxsql-jdk25 | `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.118 | [1.052, 1.220] | B worse by 5 to 22 percent |
| sw-minmaxsql-jdk25 | `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.041 | [1.007, 1.058] | B worse by 1 to 6 percent |
| sw-minmaxsql-jdk25 | `('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.033 | [1.007, 1.050] | B worse by 1 to 5 percent |
| sw-traversecost-jdk25 | `('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms')` | 11 | 1.351 | [1.330, 1.380] | B worse by 33 to 38 percent |
| sw-traversecost-jdk25 | `('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 11 | 1.033 | [1.012, 1.053] | B worse by 1 to 5 percent |
| sw-traversecost-jdk25 | `('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 11 | 1.030 | [1.016, 1.041] | B worse by 2 to 4 percent |
| sw-tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <N>) #0', 0, 'ms')` | 11 | 0.616 | [0.598, 0.840] | B better by 16 to 40 percent |
| sw-tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <N>) #0', 1, 'ns')` | 11 | 0.616 | [0.598, 0.840] | B better by 16 to 40 percent |
