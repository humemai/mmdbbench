| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| list_strings | vertices_us | gating | 1 | - | - (n 1) |
| list_strings | edges_us | gating | 1 | - | - (n 1) |
| dict | vertices_us | gating | 1 | - | - (n 1) |
| dict | edges_us | gating | 1 | - | - (n 1) |
| datetime | vertices_us | gating | 1 | - | - (n 0) |
| datetime | edges_us | gating | 1 | - | - (n 0) |
| list_floats | vertices_us | guard | 1 | - | - (n 1) |
| list_floats | edges_us | guard | 1 | - | - (n 1) |
| scalar | vertices_us | control | 1 | - | - (n 0) |
| scalar | edges_us | control | 1 | - | - (n 0) |
| scalar | wall_us | control | 1 | - | - (n 0) |
| list_strings | wall_us | info | 1 | - | - (n 1) |
| dict | wall_us | info | 1 | - | - (n 1) |
| datetime | wall_us | info | 1 | - | - (n 0) |
| list_floats | wall_us | info | 1 | - | - (n 1) |
| list_strings | rows_us | info | 1 | - | - (n 1) |
| dict | rows_us | info | 1 | - | - (n 1) |
| datetime | rows_us | info | 1 | - | - (n 0) |
| list_floats | rows_us | info | 1 | - | - (n 1) |
| scalar | rows_us | info | 1 | - | - (n 0) |

gating upper < 0.90: {'list_strings/vertices_us': False, 'list_strings/edges_us': False, 'dict/vertices_us': False, 'dict/edges_us': False, 'datetime/vertices_us': False, 'datetime/edges_us': False}; gating worse (lower > 1.00): {'list_strings/vertices_us': False, 'list_strings/edges_us': False, 'dict/vertices_us': False, 'dict/edges_us': False, 'datetime/vertices_us': False, 'datetime/edges_us': False}; guard lower <= 1.03: {'list_floats/vertices_us': False, 'list_floats/edges_us': False}; guard lower > 1.05: {'list_floats/vertices_us': False, 'list_floats/edges_us': False}; controls within [0.97, 1.03]: {'scalar/vertices_us': False, 'scalar/edges_us': False, 'scalar/wall_us': False}
VERDICT: WEAK: fewer than 10 clean pairs on a deciding figure; more rounds or a rerun, never report
WEAK
