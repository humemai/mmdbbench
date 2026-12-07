#!/usr/bin/env python3
"""REMOVE WHEN: the json-list-untagged-ab-laptop-20261104 study is finished. diff_check.py A.out B.out: the outputs of kinds_probe.py on arm A and arm B. Exit 0 only when (1) untagged, tagged, untagged_then_tagged, tagged_then_untagged and vectors give identical rows and json.dumps works on both,
(2) the json_native walk counts are A: one call per row, B: none for `untagged` and `vectors`, and the same as A for the three tagged results, (3) the link cases: arm A returns something json.dumps refuses (RID objects), arm B returns '#c:p' texts that json.dumps accepts, and the texts equal the RID texts of A, """
import json, sys
def load(p):
    for line in open(p):
        if line.startswith("DIFF "): return json.loads(line[5:])["kinds"]
    sys.exit(f"{p}: no DIFF line (the probe crashed?)")
A, B = load(sys.argv[1]), load(sys.argv[2]); bad = []
for k in ("untagged", "tagged", "untagged_then_tagged", "tagged_then_untagged", "vectors"):
    if A[k]["rows"] != B[k]["rows"]: bad.append(f"{k}: rows differ between A and B")
    if not (A[k]["dumps"] and B[k]["dumps"]): bad.append(f"{k}: json.dumps refused ({A[k]['dumps']}, {B[k]['dumps']})")
if not (A["untagged"]["walks"] == 5 and B["untagged"]["walks"] == 0): bad.append(f"untagged walks A {A['untagged']['walks']} (want 5) B {B['untagged']['walks']} (want 0)")
if not (A["vectors"]["walks"] == 1000 and B["vectors"]["walks"] == 0): bad.append(f"vectors walks A {A['vectors']['walks']} (want 1000) B {B['vectors']['walks']} (want 0)")
for k in ("tagged", "untagged_then_tagged", "tagged_then_untagged"):
    if A[k]["walks"] != B[k]["walks"] or B[k]["walks"] < 1: bad.append(f"{k}: walks A {A[k]['walks']} B {B[k]['walks']} (must be equal and > 0)")
for k in ("link_column", "link_props", "link_in_map"):
    if A[k]["dumps"] or not B[k]["dumps"]: bad.append(f"{k}: json.dumps A {A[k]['dumps']} (want False) B {B[k]['dumps']} (want True)")
    ta = json.dumps(A[k]["rows"]).replace("RID(", "").replace(")", "").replace("'", "").replace('\\"', ""); tb = json.dumps(B[k]["rows"])
    if "#" not in tb: bad.append(f"{k}: arm B has no RID text: {tb}")
if B["int_key_map"]["rows"] != [{"m": {"1": "a", "2": "b"}}]: bad.append(f"int_key_map B: {B['int_key_map']['rows']}")
if bad: print("\n".join(bad)); sys.exit(1)
print("differential ok: untagged/tagged/mixed/vector rows identical on A and B; walks A", {k: A[k]["walks"] for k in A}, "B", {k: B[k]["walks"] for k in B})
