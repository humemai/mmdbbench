# Dry run (untimed, cores 14,15, NIGHT_DRY=1, BV_SCALE 0.05, 2 timed passes; no claims)

**30 of 30 runs CHECK ok**

| unit | arm | round | CHECK ok | vertices_us (dry) | edges_us (dry) | PATH (warm-up pass) |
|---|---|---|---|---|---|---|
| list_floats | A | 0 | yes | 43.1539 | 46.6570 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| list_floats | B | 0 | yes | 138.568 | 167.831 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| list_floats | Z | 0 | yes | 43.1489 | 46.2880 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| list_strings | A | 0 | yes | 32.2353 | 45.3429 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| list_strings | B | 0 | yes | 21.7214 | 36.3220 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| list_strings | Z | 0 | yes | 29.8156 | 50.5775 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| dict | A | 0 | yes | 52.6857 | 53.9193 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| dict | B | 0 | yes | 33.2737 | 37.9550 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| dict | Z | 0 | yes | 53.9595 | 70.3092 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| datetime | A | 0 | yes | 27.3799 | 35.8275 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| datetime | B | 0 | yes | 27.7634 | 74.0798 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| datetime | Z | 0 | yes | 54.8823 | 28.7060 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| scalar | A | 0 | yes | 10.2082 | 16.7854 | cfg=main vertices=json-bulk new_edges=json-bulk chunks=20 property_matrix_calls=0 new_edge_calls=0 |
| scalar | B | 0 | yes | 12.8678 | 16.3399 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=20 property_matrix_calls=0 new_edge_calls=0 |
| scalar | Z | 0 | yes | 9.87220 | 15.9807 | cfg=main vertices=json-bulk new_edges=json-bulk chunks=20 property_matrix_calls=0 new_edge_calls=0 |
| list_floats | A | 1 | yes | 41.9055 | 66.3625 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| list_floats | B | 1 | yes | 150.457 | 158.754 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| list_floats | Z | 1 | yes | 88.4267 | 74.1686 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| list_strings | A | 1 | yes | 29.1937 | 49.9512 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| list_strings | B | 1 | yes | 34.7929 | 38.6197 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| list_strings | Z | 1 | yes | 30.9963 | 46.1612 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| dict | A | 1 | yes | 47.0157 | 65.3349 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| dict | B | 1 | yes | 24.4215 | 32.2268 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| dict | Z | 1 | yes | 46.0877 | 67.7025 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| datetime | A | 1 | yes | 27.0375 | 33.3595 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| datetime | B | 1 | yes | 23.7262 | 36.5389 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=4 property_matrix_calls=0 new_edge_calls=0 |
| datetime | Z | 1 | yes | 23.1348 | 32.2497 | cfg=main vertices=matrix new_edges=per-edge chunks=4 property_matrix_calls=4 new_edge_calls=1000 |
| scalar | A | 1 | yes | 10.2264 | 15.1148 | cfg=main vertices=json-bulk new_edges=json-bulk chunks=20 property_matrix_calls=0 new_edge_calls=0 |
| scalar | B | 1 | yes | 10.1756 | 20.3614 | cfg=new vertices=json-bulk new_edges=json-bulk chunks=20 property_matrix_calls=0 new_edge_calls=0 |
| scalar | Z | 1 | yes | 12.2615 | 16.5239 | cfg=main vertices=json-bulk new_edges=json-bulk chunks=20 property_matrix_calls=0 new_edge_calls=0 |

DRY OK
