#!/usr/bin/env python3
# REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
"""gen_min.py [OUT=min_cases.jsonl]: minimized cases for the findings of the tx-atomicity hunt (run them with run_min.sh)."""
import json, sys
S_T = "UNWIND range(1, 10) AS x CREATE (:T {k: 1000 + x, v: x, i: x % 3, s: 'a', b: true, li: [x]})"
S_U = "UNWIND range(1, 9) AS x CREATE (:U {k: 6000 + x, u: x, w: 0})"
SETUP = [dict(lang="opencypher", q=q) for q in (S_T, S_U)]
cy = lambda q, **kw: dict(lang="opencypher", q=q, **kw)
sq = lambda q, **kw: dict(lang="sql", q=q, **kw)
# A touches the record B fails on (dirty) or another record (control)
A_U1 = {"cy": cy("MATCH (m:U {u: 1}) SET m.s = 'A'"), "sql": sq("UPDATE U SET s = 'A' WHERE u = 1")}
A_U2 = {"cy": cy("MATCH (m:U {u: 2}) SET m.s = 'A'"), "sql": sq("UPDATE U SET s = 'A' WHERE u = 2")}
A_T1 = {"cy": cy("MATCH (m:T {k: 1001}) SET m.s = 'A'"), "sql": sq("UPDATE T SET s = 'A' WHERE k = 1001")}
A_T2 = {"cy": cy("MATCH (m:T {k: 1002}) SET m.s = 'A'"), "sql": sq("UPDATE T SET s = 'A' WHERE k = 1002")}
A_NONE = cy("CREATE (:C {k: 8001})")
B = {  # name -> (mech, A pool dirty, A pool control, B by language, veto)
  "max":   ("max",    A_U1, A_U2, {"cy": cy("MATCH (m:U {u: 1}) SET m.w = 99"), "sql": sq("UPDATE U SET w = 99 WHERE u = 1")}, None),
  "conv":  ("typeconv", A_U1, A_U2, {"cy": cy("MATCH (m:U {u: 1}) SET m.w = 'abc'"), "sql": sq("UPDATE U SET w = 'abc' WHERE u = 1")}, None),
  "dup":   ("unique", A_U1, A_U2, {"cy": cy("MATCH (m:U {u: 1}) SET m.u = 9"), "sql": sq("UPDATE U SET u = 9 WHERE u = 1")}, None),
  "veto":  ("veto-throw", A_T1, A_T2, {"cy": cy("MATCH (m:T {k: 1001}) SET m.v = -1"), "sql": sq("UPDATE T SET v = -1 WHERE k = 1001")}, dict(op="update", type="T", nth=1, mode="throw")),
}
cases = []
def add(name, mech, a, b, action, veto=None, tag=""):
    c = dict(id="m%03d" % len(cases), tmpl=name + tag, mech=mech, pos="min", K=1, action=action, deferred=False, setup=SETUP, stmts=[dict(a, role="A"), dict(b, role="B")])
    if veto: c["veto"] = veto
    cases.append(c)
for name, (mech, ad, ac, bs, veto) in B.items():
    for la in ("cy", "sql"):
        for lb in ("cy", "sql"):
            for action in ("commit", "lambda"):
                add("min_%s_dirty_A%s_B%s" % (name, la, lb), mech, ad[la], bs[lb], action, veto)
            add("min_%s_control_A%s_B%s" % (name, la, lb), mech, ac[la], bs[lb], "commit", veto)
    add("min_%s_noA_B" % name, mech, A_NONE, bs["cy"], "commit", veto)
# the record B fails on was created by A in the same transaction (never committed yet)
A_NEW = {"cy": cy("CREATE (:U {k: 6500, u: 50, w: 1})"), "sql": sq("INSERT INTO U SET k = 6500, u = 50, w = 1")}
BN = {"max": ({"cy": cy("MATCH (m:U {u: 50}) SET m.w = 99"), "sql": sq("UPDATE U SET w = 99 WHERE u = 50")}, None),
      "veto": ({"cy": cy("MATCH (m:U {u: 50}) SET m.s = 'B'"), "sql": sq("UPDATE U SET s = 'B' WHERE u = 50")}, dict(op="update", type="U", nth=1, mode="throw"))}
for n, (bs, veto) in BN.items():
    for la in ("cy", "sql"):
        for lb in ("cy", "sql"):
            add("min_%s_newrec_A%s_B%s" % (n, la, lb), "max" if n == "max" else "veto-throw", A_NEW[la], bs[lb], "commit", veto)
# mandatory V.p: the statement takes its own records back (#7945 path); what stays is nothing, the refusal is the question
V = [("v_edge", "MATCH (m:T {k: 1001}) CREATE (m)-[:R {w: 1}]->(:V {k: 5001})"),
     ("v_edge_loop", "CREATE (v:V {k: 5001})-[:R {w: 1}]->(v)"),
     ("v_plain", "CREATE (:V {k: 5001})"),
     ("v_edge_in", "MATCH (m:T {k: 1001}) CREATE (:V {k: 5001})-[:R {w: 1}]->(m)")]
for n, q in V:
    for action in ("commit", "lambda"):
        add("min_" + n, "mandatory", A_NONE, cy(q), action)
with open(sys.argv[1] if len(sys.argv) > 1 else "min_cases.jsonl", "w") as o:
    for c in cases: o.write(json.dumps(c) + "\n")
print(len(cases), "cases")
