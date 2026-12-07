| arm | young GCs | full GCs | copied GB | GC share of write wall | eden MB median / max | RSS high-water MiB | cgroup peak MiB | write wall s (UNTIMED, 1 run) | OOM |
|---|---|---|---|---|---|---|---|---|---|
| native 26.10.2, defaults | 1513 | 188 | 10.47 | 32.2% | 42 / 107 | 794 | 991 | 75.7 | false |
| native 26.10.2, -Xms3276m (= default max heap) | 40 | 33 | 1.13 | 6.3% | 975 / 1084 | 2271 | 2475 | 57.5 | false |
| native 26.10.2, -Xms512m | 60 | 45 | 1.51 | 8.4% | 773 / 1084 | 1918 | 2121 | 58.1 | false |
| native a9d0dd382e (26.11.1-SNAPSHOT), defaults | 1317 | 171 | 9.83 | 33.3% | 45 / 100 | 819 | 1006 | 69.0 | false |
| JVM 26.10.2, defaults (ZGC) | see below | | n/a | n/a | n/a | 3115 | 3558 | 35.9 | false |

JVM (ZGC, -Xlog:gc): zgc_minor 25  zgc_major 8  zgc_collection_s_concurrent 2.4  (completed-collection lines 33)
