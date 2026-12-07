# sourced by run_ab.sh / prep.sh. REMOVE WHEN: the native-columnar-ab-laptop study (README in this folder) is finished and its ratios are posted on the columnar PR.
# Arms: A = published preview wheel arcadedb-embedded-native 26.10.2.dev1 (PyPI), B = the columnar prototype (branch native-columnar-strings, version 26.10.2.dev1+colstr): same engine, same libjvector,
# same -march=compatibility; libarcadedb.so (arcadedb_n_insert_colp) and the bindings (columnar.py, bulk.py, database.py, dataframe.py) differ. Ratio B/A < 1 = the columnar prototype is faster.
# The two wheels are unzipped (prep.sh) and each arm runs from its own tree on PYTHONPATH; the wheel hashes and the tree hashes are pinned and checked at every start.
BASE=$HOME/build-scratch/native-columnar-ab
WHEEL_A=$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
WHEEL_B=$BASE/wheels/colstr/arcadedb_embedded_native-26.10.2.dev1+colstr-py3-none-manylinux_2_34_x86_64.whl
TREE=$BASE/x                                              # $TREE/A, $TREE/B: the unzipped wheels
TREE_SHA_A=d30480214e486880b7cfdffab8d26e31dafce4262dcde2dc67e6d61531303b84   # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE_SHA_B=369c111669fe366570e7af0b46306f7d7ad13811be4be2e0dfc89dcf1fdfcdd7
PYV=3.12
NP=2.5.4; PD=3.1.0; PA=26.0.0
ISOLATE_ARGS="-Xmx8g"        # equal isolate heap for both arms, the heap of the untimed study
ALIAS=$H/../native-ab-laptop-20261022/alias              # sitecustomize.py: import arcadedb_embedded returns the installed arcadedb_native
BULK=$H/bulk_load.py                                     # bulk-insert workload: 1M mixed documents, UNIQUE index on id, insert_many of dict rows (WL=rows) or insert_dataframe (WL=frame)
WORK=$BASE/work
