| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| list_strings | vertices_us | gating | 11 | 0.403 [0.378, 0.420] | 0.992 [0.951, 1.011] (n 11) |
| list_strings | edges_us | gating | 11 | 0.409 [0.389, 0.420] | 0.986 [0.965, 1.001] (n 11) |
| dict | vertices_us | gating | 12 | 0.265 [0.243, 0.286] | 0.991 [0.976, 1.018] (n 12) |
| dict | edges_us | gating | 12 | 0.278 [0.269, 0.298] | 1.000 [0.977, 1.016] (n 12) |
| datetime | vertices_us | gating | 12 | 0.515 [0.503, 0.550] | 1.010 [1.000, 1.038] (n 12) |
| datetime | edges_us | gating | 12 | 0.482 [0.469, 0.518] | 1.014 [0.968, 1.026] (n 12) |
| list_floats | vertices_us | guard | 11 | 1.024 [0.963, 1.109] | 1.031 [0.975, 1.068] (n 10) |
| list_floats | edges_us | guard | 11 | 1.010 [0.979, 1.027] | 1.032 [0.961, 1.070] (n 10) |
| scalar | vertices_us | control | 12 | 1.017 [0.995, 1.077] | 1.043 [0.994, 1.102] (n 12) |
| scalar | edges_us | control | 12 | 0.989 [0.948, 1.038] | 0.968 [0.899, 1.017] (n 12) |
| scalar | wall_us | control | 12 | 0.996 [0.979, 1.039] | 0.995 [0.957, 1.009] (n 12) |
| list_strings | wall_us | info | 11 | 0.480 [0.456, 0.501] | 0.986 [0.965, 1.005] (n 11) |
| dict | wall_us | info | 12 | 0.336 [0.314, 0.358] | 0.987 [0.981, 1.029] (n 12) |
| datetime | wall_us | info | 12 | 0.591 [0.557, 0.618] | 0.991 [0.980, 1.032] (n 12) |
| list_floats | wall_us | info | 11 | 1.009 [0.944, 1.037] | 1.015 [0.982, 1.071] (n 10) |
| list_strings | rows_us | info | 11 | 1.167 [1.021, 1.406] | 1.001 [0.898, 1.029] (n 11) |
| dict | rows_us | info | 12 | 1.084 [1.013, 1.233] | 1.004 [0.963, 1.100] (n 12) |
| datetime | rows_us | info | 12 | 1.014 [1.001, 1.057] | 1.003 [0.994, 1.033] (n 12) |
| list_floats | rows_us | info | 11 | 0.962 [0.942, 1.033] | 0.989 [0.939, 1.014] (n 10) |
| scalar | rows_us | info | 12 | 0.993 [0.956, 1.030] | 1.017 [0.951, 1.071] (n 12) |

gating upper < 0.90: {'list_strings/vertices_us': True, 'list_strings/edges_us': True, 'dict/vertices_us': True, 'dict/edges_us': True, 'datetime/vertices_us': True, 'datetime/edges_us': True}; gating worse (lower > 1.00): {'list_strings/vertices_us': False, 'list_strings/edges_us': False, 'dict/vertices_us': False, 'dict/edges_us': False, 'datetime/vertices_us': False, 'datetime/edges_us': False}; guard lower <= 1.03: {'list_floats/vertices_us': True, 'list_floats/edges_us': True}; guard lower > 1.05: {'list_floats/vertices_us': False, 'list_floats/edges_us': False}; controls within [0.97, 1.03]: {'scalar/vertices_us': True, 'scalar/edges_us': True, 'scalar/wall_us': True}
VERDICT: SHIP: every gating interval has its upper end below 0.90, no list_floats guard interval has its lower end above 1.03, and every scalar control median is within [0.97, 1.03]
ok
