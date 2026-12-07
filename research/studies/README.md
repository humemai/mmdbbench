# Study kits

Each directory is one study: the pre-registered rules (`README.md`, `PREREG*.md`), the scripts that run and score it, and the small tables it fixes in advance (`claims.tsv`). Raw run directories, logs, unpacked wheels and trees, files over 100 KB, and anything written as an issue or comment to a person are left out. A kit is named `<study>-<host>-<date>`; a name ending in `-2612final` measures the final 26.12.1 wheels.

The check [`research/tools/check_kits.py`](../tools/check_kits.py) runs in CI (`Test Research Tools`): every Python file compiles, every shell script parses, and a kit with a `PENDING` pin has a script that refuses it.

## Final-wheel kits (`*-laptop-20261207-2612final`)

These kits are published before the 26.12.1 release they measure, so their pins read `PENDING` in `config.env` (or `env.sh`). The study, arms, sizes, thresholds and verdict rules are already fixed in `README.md` or `PREREG*.md`. A kit with a `PENDING` pin does not run: `run_ab.sh`, or the `fetch_wheels.sh` it calls, stops with a message naming the pin.

When the release is on PyPI, the pins are filled in from PyPI's JSON by `fill.py` or `fill_pins.py` (file names, sha256 and URLs of the two wheels), and `SHA256SUMS` is written over the kit. A pin is only filled where it is `PENDING` or already the same value: a changed pin is a new kit. The study rules do not change when the pins are filled.

| kit | question |
|---|---|
| `bindings-ab-laptop-20261207-2612final` | Bulk ingest paths (`insert_columns`, dataframes, `insert_arrow`, `insert_many`), registration modes of a Python function in SQL, and related binding costs, native wheel against JVM wheel. |
| `bind316-319-laptop-20261207-2612final` | Does `insert_arrow` of a table with one `date32` column cost more than the same table with a plain number column (issues 316 and 319 of arcadedb-python). |
| `bulk-update-delete-laptop-20261207-2612final` | Changing or removing many existing records, four shapes, both wheels (issue 360). |
| `footprint-ladder-laptop-20261207-2612final` | Resident memory at each step of a small service-like workload (issue 346, step 1). |
| `idxread-357-laptop-20261207-2612final` | Read cost with no index, NOTUNIQUE, UNIQUE and UNIQUE_HASH, built before or after the load (issue 357). |
| `jvm-coldstart-313-laptop-20261207-2612final` | Cold first read and idle memory with and without the class-data-sharing archive (issue 313). |
| `reopen-first-query-laptop-20261207-2612final` | Cost of reopening a database and running the first queries, and whether `warm_up()` pays. |
| `result-transport-laptop-20261207-2612final` | Speed of each way of reading a query result into Python, native wheel against JVM wheel. |
| `vector-wheels-laptop-20261207-2612final` | Vector index build and search on the two wheels. |
| `wrapper-vs-dsl-load-laptop-20261207-2612final` | `insert_many` and `graph_batch` against the plain SQL and Cypher a user could write instead (issue 359). |

Placeholders such as `@VERSION@` in the rule texts are replaced by the same fill step.

The `*-2612final-laptop-20261206` directories are the earlier draft of the same kits and are kept as written.
