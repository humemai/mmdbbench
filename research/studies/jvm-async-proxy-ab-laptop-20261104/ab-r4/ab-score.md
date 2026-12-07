| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| create_record | cb_us | gating | 11 | 0.251 [0.240, 0.262] | 1.001 [0.971, 1.041] (n 12) |
| command | cb_us | gating | 12 | 0.347 [0.323, 0.363] | 1.045 [0.960, 1.065] (n 12) |
| sync | sync_us | control | 12 | 0.996 [0.992, 1.014] | 1.006 [0.997, 1.029] (n 12) |

control figure: sync_us (own process)
gating wins (upper < 1.00): {'create_record': True, 'command': True}; gating worse (lower > 1.00): {'create_record': False, 'command': False}; control median within [0.97, 1.03]: {'sync': True}
NON-INFERIORITY margin (DECISIONS #240 point 7, INFO, no part of the verdict; for an adoption on the type-object ground, no speed claim): every gating CI lower end <= 1.03: True {'create_record': True, 'command': True}
VERDICT: INVALID: the A/A control is not clean (command cb_us Z/A median 1.045): rerun, report nothing
ok
