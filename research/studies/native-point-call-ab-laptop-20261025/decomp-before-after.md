| component (us per call) | SELECT .. WHERE id = ? .first() before | after | lookup_by_key before | after |
|---|---|---|---|---|
| build_sql | 0.00 | 0.00 | 0.97 | 0.46 |
| encode_params | 2.39 | 0.58 | 2.81 | 0.71 |
| lib_b_x3 | 0.34 | 0.27 | 0.40 | 0.35 |
| json_loads | 4.86 | 4.49 | 5.68 | 5.14 |
| rs_init | 0.72 | 0.69 | 0.91 | 0.82 |
| first | 0.74 | 0.55 | 0.96 | 0.67 |
| rs_dealloc | 0.19 | 0.18 | 0.22 | 0.22 |
| get_element | 0.00 | 0.00 | 2.41 | 0.91 |
| whole call incl. two get() calls (real API, no timers inside) | 34.36 | 29.60 | 53.37 | 43.21 |
