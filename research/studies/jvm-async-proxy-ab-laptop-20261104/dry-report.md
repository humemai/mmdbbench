# Dry run (control sync_proc; untimed, cores 14,15, NIGHT_DRY=1, AP_SCALE 0.05, 2 timed passes; no claims)

**18 of 18 runs CHECK ok**

| unit | arm | round | CHECK ok | cb_us (dry) | sync_us (dry) | class definitions in the timed cb passes |
|---|---|---|---|---|---|---|
| create_record | A | 0 | yes | 135.394 | - | 2000 |
| create_record | B | 0 | yes | 82.2306 | - | 0 |
| create_record | Z | 0 | yes | 118.570 | - | 2000 |
| command | A | 0 | yes | 236.499 | - | 1000 |
| command | B | 0 | yes | 183.081 | - | 0 |
| command | Z | 0 | yes | 222.318 | - | 1000 |
| sync | A | 0 | yes | - | 66.8324 | - |
| sync | B | 0 | yes | - | 73.0508 | - |
| sync | Z | 0 | yes | - | 70.0137 | - |
| create_record | A | 1 | yes | 88.1859 | - | 2000 |
| create_record | B | 1 | yes | 82.0769 | - | 0 |
| create_record | Z | 1 | yes | 124.356 | - | 2000 |
| command | A | 1 | yes | 241.271 | - | 1000 |
| command | B | 1 | yes | 183.203 | - | 0 |
| command | Z | 1 | yes | 232.571 | - | 1000 |
| sync | A | 1 | yes | - | 68.9436 | - |
| sync | B | 1 | yes | - | 80.6413 | - |
| sync | Z | 1 | yes | - | 69.2520 | - |

DRY OK
