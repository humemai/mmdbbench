#!/usr/bin/env python3
"""REMOVE WHEN: the native-tx-glue-ab-laptop-20261104 study is finished. diff_check.py A.out B.out: the outputs of state_probe.py on arm A (main) and arm B (PR 226). Exit 0 only when every observation (`kinds`: values, states, error class, error text, `.native` keys, Java chain) is identical on A and B, the closed-database errors are present on both, and the decode counts show the cut:
A decodes once for begin, commit, rollback and is_transaction_active (the cases that do not read a field of the reply), B decodes none; both decode a state read."""
import json, sys


def load(p):
    for line in open(p):
        if line.startswith("DIFF "):
            return json.loads(line[5:])
    sys.exit(f"{p}: no DIFF line (the probe crashed?)")


A, B = load(sys.argv[1]), load(sys.argv[2])
bad = []
for k in sorted(set(A["kinds"]) | set(B["kinds"])):
    if A["kinds"].get(k) != B["kinds"].get(k):
        bad.append(f"{k}: A {A['kinds'].get(k)} != B {B['kinds'].get(k)}")
# rollback_without_begin is not here: on main the native rollback() without begin() returns None (no error); it is still compared A against B above (2026-11-04)
for k in ("commit_without_begin", "closed.begin", "closed.commit", "closed.rollback", "closed.is_transaction_active"):
    if "error" not in A["kinds"].get(k, {}):
        bad.append(f"{k}: A raised nothing (the differential would compare two non-errors)")
for k, want_a in (("begin", 1), ("active_idle", 1), ("active_in_tx", 1), ("active_after_commit", 1), ("commit", 1)):
    if A["decodes"].get(k) != want_a or B["decodes"].get(k) != 0:
        bad.append(f"{k}: decodes A {A['decodes'].get(k)} (want {want_a}) B {B['decodes'].get(k)} (want 0)")
for k in ("mark_idle", "mark_depth1", "begin_state"):
    if A["decodes"].get(k, 0) < 1 or B["decodes"].get(k, 0) < 1:
        bad.append(f"{k}: a state read must decode on both (A {A['decodes'].get(k)}, B {B['decodes'].get(k)})")
if bad:
    print("\n".join(bad))
    sys.exit(1)
print("differential ok:", len(A["kinds"]), "observations identical on A and B; decodes A", A["decodes"], "B", B["decodes"])
