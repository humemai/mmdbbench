| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| create_record | cb_us | gating | 12 | 0.240 [0.239, 0.252] | 0.999 [0.977, 1.020] (n 12) |
| create_record | sync_us | control | 12 | 0.334 [0.312, 0.383] | 0.999 [0.899, 1.018] (n 12) |
| command | cb_us | gating | 12 | 0.310 [0.296, 0.323] | 0.961 [0.946, 1.009] (n 12) |
| command | sync_us | control | 12 | 0.350 [0.270, 0.396] | 0.998 [0.780, 1.056] (n 12) |

control figure: sync_us
gating wins (upper < 1.00): {'create_record': True, 'command': True}; gating worse (lower > 1.00): {'create_record': False, 'command': False}; control median within [0.97, 1.03]: {'create_record': False, 'command': False}
NON-INFERIORITY margin (DECISIONS #240 point 7, INFO, no part of the verdict; for an adoption on the type-object ground, no speed claim): every gating CI lower end <= 1.03: True {'create_record': True, 'command': True}
VERDICT: INVALID: the A/A control is not clean (command cb_us Z/A median 0.961): rerun, report nothing
ok
