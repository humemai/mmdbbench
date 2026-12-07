| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| create_record | cb_us | gating | 11 | 0.245 [0.235, 0.254] | 1.018 [0.986, 1.028] (n 11) |
| create_record | nocb_us | control | 11 | 1.003 [0.838, 1.070] | 1.192 [0.955, 1.261] (n 11) |
| command | cb_us | gating | 12 | 0.347 [0.330, 0.403] | 1.001 [0.962, 1.019] (n 12) |
| command | nocb_us | control | 12 | 0.333 [0.304, 0.426] | 0.887 [0.804, 1.056] (n 12) |

gating wins (upper < 1.00): {'create_record': True, 'command': True}; gating worse (lower > 1.00): {'create_record': False, 'command': False}; control median within [0.97, 1.03]: {'create_record': True, 'command': False}
NON-INFERIORITY margin (DECISIONS #240 point 7, INFO, no part of the verdict; for an adoption on the type-object ground, no speed claim): every gating CI lower end <= 1.03: True {'create_record': True, 'command': True}
VERDICT: INVALID: the A/A control is not clean (create_record nocb_us Z/A median 1.192; command nocb_us Z/A median 0.887): rerun, report nothing
ok
