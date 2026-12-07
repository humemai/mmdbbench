### Native wheel: wall-clock split per arm (seconds, 1M rows unless noted; mean of `n` runs)

`rows` = `.tolist()` + dict build; `serialize` = `json_bulk_dumps` (type-check loop + `json.dumps`, of which `dumps`); `utf8` = payload encode; `crossing call` = the whole entry-point call (crossing + in-image parse + engine insert + reply); `pack` = Python-side column packing of `insert_columns`; `commit` = commit crossings (inside `insert_many`). `other` = load - listed parts.

| arm | n | load s | rows/s | spread % | rows | serialize | dumps | utf8 | pack | crossing call | commit | other | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n-cols-num-i0 | 2 | 6.5 | 153182 | 0 | 0.0 | 0.0 | 0.0 | 0.00 | 0.03 | 6.5 | 0.00 | 0.0 | 28 | 0.2 | 1.3 | 0.4 | 269 | ok |
| n-cols-numvec-i0 | 2 | 5.3 | 190137 | 1 | 0.0 | 0.0 | 0.0 | 0.00 | 0.13 | 5.1 | 0.00 | 0.0 | 41 | 0.8 | 2.1 | 1.4 | 870 | ok |
| n-cols-numvec-i1 | 2 | 13.6 | 73584 | 0 | 0.0 | 0.0 | 0.0 | 0.00 | 0.14 | 13.5 | 0.00 | 0.0 | 165 | 3.5 | 9.0 | 3.6 | 903 | ok |
| n-json-mixed-i0 | 2 | 34.6 | 28921 | 0 | 2.5 | 14.2 | 11.1 | 0.09 | 0.00 | 17.1 | 0.28 | 0.4 | 164 | 3.1 | 8.4 | 3.3 | 960 | ok |
| n-json-mixed-i1 | 2 | 43.5 | 22991 | 0 | 2.5 | 14.2 | 11.1 | 0.10 | 0.00 | 19.3 | 7.01 | 0.4 | 296 | 6.4 | 15.2 | 5.6 | 985 | ok |
| n-json-num-i0 | 2 | 8.3 | 119958 | 0 | 0.4 | 0.6 | 0.5 | 0.01 | 0.00 | 7.1 | 0.15 | 0.1 | 32 | 0.3 | 1.5 | 0.4 | 235 | ok |
| n-json-numvec-i0 | 2 | 32.6 | 30668 | 0 | 2.1 | 13.9 | 10.9 | 0.08 | 0.00 | 15.7 | 0.44 | 0.3 | 156 | 2.6 | 8.1 | 2.7 | 752 | ok |
| n-json-numvec-i1 | 2 | 40.8 | 24517 | 1 | 2.1 | 13.8 | 10.8 | 0.08 | 0.00 | 17.9 | 6.56 | 0.3 | 294 | 5.4 | 14.8 | 4.9 | 792 | ok |
| n-probe-mixed-i0 | 2 | 3.5 | 28366 | 0 | 0.2 | 1.4 | 1.1 | 0.03 | 0.00 | 1.8 | 0.03 | 0.0 | 18 | 0.4 | 0.9 | 0.5 | 448 | ok |
| n-probe-numvec-i0 | 2 | 3.3 | 30442 | 0 | 0.2 | 1.4 | 1.1 | 0.03 | 0.00 | 1.6 | 0.02 | 0.0 | 18 | 0.3 | 0.9 | 0.4 | 404 | ok |
| n-sql-mixed-i0 | 2 | 4.9 | 20522 | 0 | 0.0 | 0.0 | 0.0 | 0.00 | 0.00 | 0.0 | 0.03 | 0.0 | 36 | 0.4 | 1.7 | 0.6 | 382 | ok |

### JVM wheels (Serial GC, `-Xmx8g`; same workload; `main` = JSON text, `branch` = PR #496: vectors binary beside the JSON, `insert_columns` typed arrays)

| arm | n | load s | rows/s | spread % | rows | serialize | split vectors | chunk call (Java side + bridge) | commit | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b-cols-mixed-i0 | 2 | 4.5 | 223913 | 1 | 0.0 | 0.0 | 0.0 | 4.5 | 0.00 | 45 | 1.1 | 2.6 | 1.0 | 1339 | ok |
| b-cols-mixed-i1 | 2 | 9.8 | 102300 | 3 | 0.0 | 0.0 | 0.0 | 9.8 | 0.00 | 166 | 2.9 | 9.1 | 2.7 | 2506 | ok |
| b-cols-numvec-i0 | 2 | 2.6 | 387753 | 5 | 0.0 | 0.0 | 0.0 | 2.6 | 0.00 | 16 | 0.4 | 2.1 | 0.5 | 931 | ok |
| b-json-mixed-i0 | 2 | 14.0 | 71344 | 1 | 2.5 | 1.1 | 1.4 | 10.2 | 1.01 | 70 | 1.9 | 3.9 | 1.5 | 1782 | ok |
| b-json-mixed-i1 | 2 | 20.7 | 48264 | 2 | 2.5 | 1.6 | 1.9 | 9.6 | 8.02 | 92 | 3.1 | 10.2 | 2.2 | 1277 | ok |
| b-json-numvec-i0 | 2 | 10.6 | 94180 | 3 | 2.1 | 0.9 | 1.3 | 7.7 | 0.50 | 57 | 1.4 | 3.2 | 1.1 | 1302 | ok |
| j-json-mixed-i0 | 2 | 39.1 | 25588 | 8 | 2.5 | 14.3 | 0.0 | 35.7 | 0.55 | 120 | 5.9 | 15.1 | 4.6 | 4125 | ok |
| j-json-mixed-i1 | 2 | 44.1 | 22665 | 2 | 2.5 | 14.4 | 0.0 | 35.7 | 5.45 | 112 | 5.8 | 21.8 | 4.4 | 1910 | ok |
| j-json-numvec-i0 | 2 | 41.2 | 24272 | 0 | 2.1 | 14.0 | 0.0 | 38.2 | 0.53 | 270 | 8.7 | 14.9 | 7.1 | 6082 | ok |

### Crossing alone (`[]` padded with whitespace to the average chunk; strlen + copy into the image + whitespace scan)

| payload | bytes per 10k-row chunk | ms per chunk | ms per 1M rows (100 chunks) |
|---|---|---|---|
| mixed | 7,665,460 | 8.3 | 834 |
| numvec | 7,206,577 | 7.8 | 785 |

### Python-side pieces, 1M rows, best of 2-3 (`packcost.py`, no database)

| piece | s |
|---|---|
| json_route_all_columns | 13.564 |
| json_route_numvec | 13.4 |
| json_route_strings_only | 0.47 |
| bin_numeric_tobytes | 0.018 |
| bin_vector_tobytes | 0.047 |
| bin_strings_ascii_join | 0.088 |
| bin_strings_utf8_perstring | 0.245 |

### The rule: JSON share on the mixed 1M-document load

JSON proper = serialize + utf8 encode (Python) + in-image text cost P. P is the crossing-call time of the JSON arm minus that of `insert_columns` on the same numeric+vector data (`cols` arm; both run the same `set`/`save` loop in `BulkOps`). Low bound: strings add only engine cost (P from numvec); high bound: all the extra time of the mixed arm over the `cols` arm is text (P = mixed JSON call - `cols` call). Allocation and copy are in-image heap only (the GC log cannot see Python).

| shape | wall s | serialize+utf8 s | P low s | P high s | JSON share of wall (low..high) | + row building (tolist, dict) | alloc GB | JSON alloc share (low..high) | copied GB | JSON copied share (low..high) |
|---|---|---|---|---|---|---|---|---|---|---|
| UNIQUE index on id | 43.5 | 14.3 | 4.4 | 5.8 | 43% .. 46% | +6% | 15.2 | 38% .. 41% | 5.6 | 22% .. 35% |
| no index | 34.6 | 14.3 | 10.6 | 12.0 | 72% .. 76% | +7% | 8.4 | 70% .. 75% | 3.3 | 40% .. 58% |

### Verdict (indexed shape, midpoint of the range)

| measure | JSON share (midpoint) | >= 25%? |
|---|---|---|
| wall | 45% | yes |
| alloc | 39% | yes |
| copied | 28% | yes |

**Rule: BUILD the prototype (wall, alloc, copied >= 25%).**

- Binary crossing, strings packed as ASCII blob + offsets: saves serialize+utf8 14.3 s + in-image text 5.1 s (midpoint; range 4.4..5.8) - packing 0.2 s = **19.2 s of 43.5 s (44%)**, load 43.5 -> 24.3 s (1.79x). With the caller handing columns instead of rows it also drops row building (2.5 s): 21.7 s (50%).

- Binary crossing, strings packed as per-string UTF-8: saves serialize+utf8 14.3 s + in-image text 5.1 s (midpoint; range 4.4..5.8) - packing 0.4 s = **19.0 s of 43.5 s (44%)**, load 43.5 -> 24.5 s (1.78x). With the caller handing columns instead of rows it also drops row building (2.5 s): 21.6 s (50%).
- In-image allocation: 15.2 GB -> about 9.2 GB; copied 5.6 GB -> about 4.0 GB (midpoint of the range; Python-side allocation not in these logs).
- Reference, JVM wheel, same data, indexed: JSON `main` 44.1 s; `branch` binary vectors 20.7 s; `branch` `insert_columns` 9.8 s (0.22x of main). Native JSON 43.5 s; native `insert_columns` is numeric+vector only (`n-cols-numvec-i1` 13.6 s vs `n-json-numvec-i1` 40.8 s).
