#!/usr/bin/env python3
"""REMOVE WHEN: the insert-many-temporal-ab-laptop-20261104 study is finished. diff_check.py A.out B.out: the outputs of kinds_probe.py on arm A and arm B. Exit 0 only when (1) the stored records are identical for both types (declared, schemaless), (2) arm A crossed arcadedb_n_exec_many and not
arcadedb_n_insert_rows (main: the whole chunk on the statement path), (3) arm B crossed arcadedb_n_insert_rows once per type and neither arcadedb_n_exec_many nor arcadedb_n_insert_colp, (4) every record is present (17 each)."""
import json, sys
def load(p):
    for line in open(p):
        if line.startswith("DIFF "): return json.loads(line[5:])
    sys.exit(f"{p}: no DIFF line (the probe crashed?)")
A, B = load(sys.argv[1]), load(sys.argv[2]); bad = []
for t in ("T1", "T2"):
    if A[t]["records"] != B[t]["records"]: bad.append(f"{t}: stored records differ between arm A and arm B")
    if len(A[t]["records"]) != 17 or len(B[t]["records"]) != 17: bad.append(f"{t}: expected 17 records in each arm")
    ea, eb = A[t]["entries"], B[t]["entries"]
    if not (ea.get("arcadedb_n_exec_many", 0) >= 1 and not ea.get("arcadedb_n_insert_rows")): bad.append(f"{t}: arm A entries {ea}: expected exec_many and no insert_rows")
    if not (eb.get("arcadedb_n_insert_rows") == 1 and not eb.get("arcadedb_n_exec_many") and not eb.get("arcadedb_n_insert_colp")): bad.append(f"{t}: arm B entries {eb}: expected exactly one insert_rows")
if bad: print("\n".join(bad)); sys.exit(1)
print("differential ok: 17 kinds x declared/schemaless identical on A and B; A", A["T1"]["entries"], "B", B["T1"]["entries"])
