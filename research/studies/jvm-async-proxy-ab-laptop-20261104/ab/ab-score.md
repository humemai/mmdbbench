| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| create_record | cb_us | gating | 11 | 0.258 [0.245, 0.263] | 0.996 [0.983, 1.054] (n 9) |
| create_record | nocb_us | control | 11 | 0.950 [0.763, 1.056] | 0.907 [0.786, 1.230] (n 9) |
| command | cb_us | gating | 10 | 0.343 [0.297, 0.355] | 0.959 [0.899, 1.024] (n 9) |
| command | nocb_us | control | 10 | 0.460 [0.393, 0.511] | 0.979 [0.850, 1.205] (n 9) |

gating wins (upper < 1.00): {'create_record': True, 'command': True}; gating worse (lower > 1.00): {'create_record': False, 'command': False}; control median within [0.97, 1.03]: {'create_record': False, 'command': False}
NON-INFERIORITY margin (DECISIONS #240 point 7, INFO, no part of the verdict; for an adoption on the type-object ground, no speed claim): every gating CI lower end <= 1.03: True {'create_record': True, 'command': True}
VERDICT: INVALID: the A/A control is not clean (create_record nocb_us Z/A median 0.907; command cb_us Z/A median 0.959): rerun, report nothing
ok
