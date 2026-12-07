| case | arm | limit | outcome | max heap MB | peak RSS MB | cgroup peak MB |
|---|---|---|---|---|---|---|
| p1-2g | d80 | 2g | CLEAN | 1638 | 54 | 22 |
| p1-2g | h50 | 2g | CLEAN | 1023 | 54 | 19 |
| p1-4g | d80 | 4g | CLEAN | 3276 | 54 | 19 |
| p1-4g | h50 | 4g | CLEAN | 2047 | 54 | 20 |
| p1-8g | d80 | 8g | CLEAN | 6553 | 54 | 20 |
| p1-8g | h50 | 8g | CLEAN | 4095 | 54 | 19 |
| p2a-r1 | d80 | 2g | CLEAN | 1638 | 1518 | 1715 |
| p2a-r1 | h50 | 2g | CLEAN | 1023 | 1518 | 1715 |
| p2a-r2 | d80 | 2g | CLEAN | 1638 | 1516 | 1713 |
| p2a-r2 | h50 | 2g | CLEAN | 1023 | 1433 | 1629 |
| p2b-r1 | d80 | 2g | KILLED (kernel OOM-kill, exit 137) | 1638 | 1713 | 1910 |
| p2b-r1 | h50 | 2g | KILLED (kernel OOM-kill, exit 137) | 1023 | 1773 | 1969 |
| p2b-r2 | d80 | 2g | KILLED (kernel OOM-kill, exit 137) | 1638 | 1713 | 1911 |
| p2b-r2 | h50 | 2g | KILLED (kernel OOM-kill, exit 137) | 1023 | 1774 | 1971 |
| p2b-r3 | d80 | 2g | KILLED (kernel OOM-kill, exit 137) | 1638 | 1771 | 1969 |
| p2b-r3 | h50 | 2g | KILLED (kernel OOM-kill, exit 137) | 1023 | 1772 | 1969 |
| p2c-r1 | d80 | 2g | KILLED (kernel OOM-kill, exit 137) | 1638 | 1006 | 1366 |
| p2c-r1 | h50 | 2g | CLEAN | 1023 | 1900 | 2048 |
| p2c-r2 | d80 | 2g | KILLED (kernel OOM-kill, exit 137) | 1638 | 999 | 1353 |
| p2c-r2 | h50 | 2g | CLEAN | 1023 | 1901 | 2048 |
| p2c-r3 | d80 | 2g | KILLED (kernel OOM-kill, exit 137) | 1638 | 1005 | 1366 |
| p2c-r3 | h50 | 2g | CLEAN | 1023 | 1901 | 2048 |
| p2d-r1 | d80 | 4g | KILLED (kernel OOM-kill, exit 137) | 3276 | 3416 | 4066 |
| p2d-r1 | h50 | 4g | CLEAN | 2047 | 3745 | 4096 |
| p2d-r2 | d80 | 4g | KILLED (kernel OOM-kill, exit 137) | 3276 | 3415 | 4077 |
| p2d-r2 | h50 | 4g | CLEAN | 2047 | 3515 | 4096 |
| p2d-r3 | d80 | 4g | KILLED (kernel OOM-kill, exit 137) | 3276 | 3463 | 4096 |
| p2d-r3 | h50 | 4g | CLEAN | 2047 | 3509 | 4096 |
| p2e-r1 | d80 | 4g | KILLED (kernel OOM-kill, exit 137) | 3276 | 4013 | 4096 |
| p2e-r1 | h50 | 4g | CLEAN | 2047 | 4073 | 4096 |
| p2e-r2 | d80 | 4g | KILLED (kernel OOM-kill, exit 137) | 3276 | 3877 | 4096 |
| p2e-r2 | h50 | 4g | KILLED (kernel OOM-kill, exit 137) | 2047 | 3514 | 4096 |
| p3-two-r1 | d80 | 4g | CLEAN [2 of 2 processes ended] | 3276 | 1705 | 3777 |
| p3-two-r1 | h50 | 4g | CLEAN [2 of 2 processes ended] | 2047 | 1705 | 3399 |
| p3-two-r2 | d80 | 4g | CLEAN [2 of 2 processes ended] | 3276 | 1705 | 3781 |
| p3-two-r2 | h50 | 4g | CLEAN [2 of 2 processes ended] | 2047 | 1518 | 3396 |
| p4-conc | d80 | 4g | CLEAN ins=1114660 qry=334398 retry=0 err=0 | 3276 | 1889 | 4096 |
| p4-conc | h50 | 4g | CLEAN ins=1179980 qry=353994 retry=0 err=0 | 2047 | 1885 | 4096 |
