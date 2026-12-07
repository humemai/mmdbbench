## create_vertices (load us per vertex, untimed)
| shape | native ndarray | native columns_2d ref | native ndarray / ref | native F-text / matrix bytes | JVM harness (JArray) | JVM ndarray | JVM harness / ndarray | native ndarray / JVM ndarray (different engines) |
|---|---|---|---|---|---|---|---|---|
| l3d_sift | 34.55 | 12.60 | 2.74x | 1.74x | 21.72 | 9.17 | 2.37x | 3.77x |
| l3d_deep | 70.35 | 12.20 | 5.77x | 5.28x | 11.83 | 5.87 | 2.02x | 11.98x |
| e2_64 | 48.59 | 9.90 | 4.91x | 5.35x | 13.04 | 5.88 | 2.22x | 8.26x |

## insert_many sparse (net us per row = wall minus the generator, untimed)
| shape | native net | JVM net | native / JVM (different engines) | native text chars | native path |
|---|---|---|---|---|---|
| sparse30 | 82.80 | 39.77 | 2.08x | 81621820 | json_rows (arcadedb_n_insert_rows, one JSON text) |
| sparse30_noidx | 35.60 | 14.42 | 2.47x | 81621820 | json_rows (arcadedb_n_insert_rows, one JSON text) |
| sparse_ragged | 92.62 | 66.89 | 1.38x | 88288760 | json_rows (arcadedb_n_insert_rows, one JSON text) |
| l4_point | 15.84 | 13.61 | 1.16x | 0 | columnar (by address, no JSON text) |
