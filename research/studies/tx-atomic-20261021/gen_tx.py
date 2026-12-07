#!/usr/bin/env python3
# REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
"""gen_tx.py [OUT=cases.jsonl] [SEED=1] [REPS=2]: statement-atomicity cases for ArcadeDB (upstream #10379, fixed in PR #10413).

A case = setup statements, then inside ONE caller transaction [A ok, B fails halfway, (C ok)], then commit / rollback / continue / lambda.
Graph used by B (TxAtomic.java declares the schema once): T k=1001..1010 (v i s b li), U k=6001..6009 (u unique INTEGER, w INTEGER max 5),
V (p mandatory, q) for the existence-constraint take-back (#7945) path, C/M/F/Q scratch types, edge types R S E2 (E2 unique on @out,@in).
A and C come from the w1 write cases of repros/cypher-writes-20261017 (seed graph + query, only those that succeeded alone in a transaction)
or from small fixed cypher / sql pools. B rows are x = 1..8; the failure is at row K in {1, 4, 8}."""
import json, random, re, sys, collections, os

HERE = os.path.dirname(os.path.abspath(__file__))
W1 = os.path.join(HERE, "..", "cypher-writes-20261017", "out-58e00054b1")
N = 8
POS = {"first": 1, "mid": 4, "last": 8}
POS7 = {"first": 1, "mid": 4, "last": 7}
ACTIONS = ["commit", "rollback", "continue", "lambda"]

S_T = "UNWIND range(1, 10) AS x CREATE (:T {k: 1000 + x, v: x, i: x % 3, s: 'a', b: true, li: [x]})"
S_U = "UNWIND range(1, 9) AS x CREATE (:U {k: 6000 + x, u: x, w: 0})"
RELS = {
    "generic": ["MATCH (a:T {k: 1002}), (b:T {k: 1003}) CREATE (a)-[:R {w: 1}]->(b)",
                "MATCH (a:T {k: 1009}), (b:T {k: 1010}) CREATE (a)-[:R {w: 2}]->(b)"],
    "chain": ["UNWIND range(1, 9) AS x MATCH (a:T {k: 1000 + x}), (b:T {k: 1001 + x}) CREATE (a)-[:R {w: x}]->(b)"],
    "none": [],
}

def cy(q, **kw): return dict(lang="opencypher", q=q, **kw)
def sq(q, **kw): return dict(lang="sql", q=q, **kw)
def ss(q, **kw): return dict(lang="sqlscript", q=q, **kw)

M = "UNWIND range(1, %d) AS x MATCH (m:T {k: 1000 + x})" % N
def F(K): return " RETURN 1 / (x - %d) AS _e" % K

# kind -> (mech, builder(K) -> statement dict, opts)   opts: rels, posmap, deferred, veto(K)->dict, extra list of (suffix, patch)
KINDS = {}
def kind(name, mech, build, **opts): KINDS[name] = (mech, build, opts)

# ---- openCypher, failing expression after the write of row K (or inside the write)
kind("c_set", "div0", lambda K: cy(M + " SET m.v = -x" + F(K)))
kind("c_set_first_row_only", "div0", lambda K: cy(M + " SET m.v = -x" + F(K), consume="first"))
kind("c_set_in_expr", "div0", lambda K: cy(M + " SET m.v = 100 / (x - %d)" % K))
kind("c_set_type_err", "typeerr", lambda K: cy(M + " SET m.v = CASE WHEN x = %d THEN sqrt('a') ELSE -x END" % K))
kind("c_set_map_add", "div0", lambda K: cy(M + " SET m += {v: -x, s: 'b'}" + F(K)))
kind("c_set_map_replace", "div0", lambda K: cy(M + " SET m = {k: m.k, v: -x}" + F(K)))
kind("c_label_add", "div0", lambda K: cy(M + " SET m:Q" + F(K)))
kind("c_label_remove", "div0", lambda K: cy(M + " REMOVE m:T" + F(K)))
kind("c_remove_prop", "div0", lambda K: cy(M + " REMOVE m.s, m.li" + F(K)))
kind("c_create", "div0", lambda K: cy("UNWIND range(1, %d) AS x CREATE (:C {k: 2000 + x, v: x})" % N + F(K)))
kind("c_create_chain", "div0", lambda K: cy("UNWIND range(1, %d) AS x CREATE (:C {k: 2000 + x})-[:R {w: x}]->(:C {k: 2100 + x})" % N + F(K)))
kind("c_create_rel", "div0", lambda K: cy(M + " MATCH (o:T {k: 1001 + x}) CREATE (m)-[:R {w: x}]->(o)" + F(K)))
kind("c_merge_node", "div0", lambda K: cy("UNWIND range(1, %d) AS x MERGE (m:M {k: 3000 + x}) ON CREATE SET m.v = x" % N + F(K)))
kind("c_merge_rel", "div0", lambda K: cy(M + " MERGE (m)-[r:S]->(o:M {k: 3000 + x}) ON CREATE SET r.w = x" + F(K)))
kind("c_delete_detach", "div0", lambda K: cy(M + " DETACH DELETE m" + F(K)))
kind("c_delete_nondetach", "natural", lambda K: cy(M + " DELETE m"), rels="nondetach")
kind("c_delete_rel", "div0", lambda K: cy("UNWIND range(1, %d) AS x MATCH (:T {k: 1000 + x})-[r:R]->(:T {k: 1001 + x}) DELETE r" % N + F(K)), rels="chain")
kind("c_foreach_create", "div0", lambda K: cy("FOREACH (x IN range(1, %d) | CREATE (:F {k: 4000 + x, v: 10 / (%d - x)}))" % (N, K)))
kind("c_foreach_set", "div0", lambda K: cy("MATCH (m:T) WHERE m.k > 1000 AND m.k <= 1008 WITH m ORDER BY m.k WITH collect(m) AS ms FOREACH (m IN ms | SET m.v = 10 / (m.k - %d))" % (1000 + K)))
kind("c_call_subquery", "div0", lambda K: cy("UNWIND range(1, %d) AS x CALL { WITH x CREATE (:C {k: 2000 + x}) } RETURN 1 / (x - %d) AS _e" % (N, K)))
kind("c_multi_write", "div0", lambda K: cy(M + " SET m.v = -x WITH m, x CREATE (:C {k: 2000 + x}) WITH x" + F(K)))
kind("c_param", "div0", lambda K: cy(M + " SET m.v = -x RETURN 1 / (x - $kk) AS _e", api="map", params={"kk": K}))
# ---- schema driven (constraint violation, conversion, max)
kind("c_unique_set", "unique", lambda K: cy("UNWIND range(1, %d) AS x MATCH (m:U {u: x}) SET m.u = CASE WHEN x < %d THEN 100 + x ELSE %d END" % (N, K, N + 1)))
kind("c_unique_create", "unique-deferred", lambda K: cy("UNWIND range(1, %d) AS x CREATE (:U {k: 6100 + x, u: CASE WHEN x = %d THEN 1 ELSE 200 + x END})" % (N, K)), deferred=True)
kind("c_max_set", "max", lambda K: cy("UNWIND range(1, %d) AS x MATCH (m:U {u: x}) SET m.w = CASE WHEN x < %d THEN 1 ELSE 99 END" % (N, K)))
kind("c_conv_set", "typeconv", lambda K: cy("UNWIND range(1, %d) AS x MATCH (m:U {u: x}) SET m.w = CASE WHEN x < %d THEN 1 ELSE 'abc' END" % (N, K)))
kind("c_unique_edge", "unique", lambda K: cy("MATCH (a:T {k: 1001}) UNWIND range(1, 7) AS x MATCH (b:T {k: 1001 + x}) CREATE (a)-[:E2 {w: x}]->(b)"), rels="e2", posmap=POS7)
# ---- existence constraint take-back path (V.p mandatory): the statement takes its own records back
kind("c_v_plain", "mandatory", lambda K: cy("UNWIND range(1, %d) AS x CREATE (:V {k: 5000 + x})" % N), once=True)
kind("c_v_after_t", "mandatory+stays", lambda K: cy(M + " SET m.v = -x CREATE (:V {k: 5000 + x})"), once=True)
kind("c_v_set_after", "mandatory", lambda K: cy("UNWIND range(1, %d) AS x CREATE (v:V {k: 5000 + x}) SET v.q = x" % N), once=True)
kind("c_v_edge", "mandatory+stays", lambda K: cy(M + " CREATE (m)-[:R {w: x}]->(:V {k: 5000 + x})"), once=True)
kind("c_v_edge_in", "mandatory", lambda K: cy("UNWIND range(1, %d) AS x CREATE (v:V {k: 5000 + x})-[:R {w: x}]->(v)" % N), once=True)
kind("c_v_partial_p", "mandatory+stays", lambda K: cy("UNWIND range(1, %d) AS x CREATE (v:V {k: 5000 + x}) SET v.p = CASE WHEN x < %d THEN 'ok' ELSE null END" % (N, K)))
kind("c_v_merge", "mandatory", lambda K: cy("UNWIND range(1, %d) AS x MERGE (v:V {k: 5000 + x}) ON CREATE SET v.q = x" % N), once=True)
kind("c_v_then_fail", "mandatory+div0", lambda K: cy("UNWIND range(1, %d) AS x CREATE (v:V {k: 5000 + x}) SET v.p = 'ok'" % N + F(K)))
# ---- SQL
kind("s_upd_unique_if", "unique", lambda K: sq("UPDATE U SET u = if(u < %d, 100 + u, %d) WHERE u <= %d" % (K, N + 1, N)))
kind("s_upd_unique_plain", "unique", lambda K: sq("UPDATE U SET u = 20 WHERE u <= %d" % (K + 1)))
kind("s_upd_max_if", "max", lambda K: sq("UPDATE U SET w = if(u < %d, 1, 99) WHERE u <= %d" % (K, N)))
kind("s_upd_conv_if", "typeconv", lambda K: sq("UPDATE U SET w = if(u < %d, 1, 'abc') WHERE u <= %d" % (K, N)))
kind("s_upd_div", "div0", lambda K: sq("UPDATE T SET v = -1 * (10 / (k - %d)) WHERE k > 1000 AND k <= 1008" % (1000 + K)))
kind("s_upd_return_after", "div0", lambda K: sq("UPDATE T SET v = -1 WHERE k > 1000 AND k <= 1008 RETURN AFTER 1 / (k - %d)" % (1000 + K)))
kind("s_insert_values_unique", "unique", lambda K: sq("INSERT INTO U (k, u) VALUES " + ", ".join("(%d, %d)" % (7000 + i, 3 if i == K else 100 + i) for i in range(1, N + 1))))
kind("s_insert_select_div", "div0", lambda K: sq("INSERT INTO C FROM SELECT k + 2000 AS k, 1 / (k - %d) AS v FROM T WHERE k > 1000 AND k <= 1008" % (1000 + K)))
kind("s_delete_div", "div0", lambda K: sq("DELETE VERTEX T WHERE k > 1000 AND k <= 1008 AND 1 / (k - %d) <> 0" % (1000 + K)))
kind("s_edge_unique", "unique", lambda K: sq("CREATE EDGE E2 FROM (SELECT FROM T WHERE k = 1001) TO (SELECT FROM T WHERE k > 1001 AND k <= 1008) SET w = 1"), rels="e2", posmap=POS7)
# ---- SQL scripts: several statements, the K-th fails after the K-1 before it wrote
def script_mixed(K):
    parts = ["UPDATE U SET u = 9 WHERE u = 1" if i == K else "INSERT INTO C SET k = %d" % (2000 + i) for i in range(1, N + 1)]
    return "; ".join(parts) + ";"
kind("ss_mixed", "unique", lambda K: ss(script_mixed(K)))
kind("ss_mixed_execute", "unique", lambda K: ss(script_mixed(K), api="execute"))
kind("ss_updates", "unique", lambda K: ss("; ".join("UPDATE U SET u = %d WHERE u = %d" % (N + 1 if i == K else 100 + i, i) for i in range(1, N + 1)) + ";"))
kind("ss_begin_commit", "unique", lambda K: ss("BEGIN; INSERT INTO C SET k = 2001; UPDATE U SET u = 9 WHERE u = 1; COMMIT;"), once=True)
kind("ss_begin_commit_retry", "unique", lambda K: ss("BEGIN; INSERT INTO C SET k = 2001; UPDATE U SET u = 9 WHERE u = 1; COMMIT RETRY 1;"), once=True)
kind("ss_let_return", "unique", lambda K: ss("LET a = INSERT INTO C SET k = 2001; UPDATE U SET u = 9 WHERE u = 1; RETURN $a;"), once=True)
# ---- listener veto (BeforeRecord*Listener throws, or returns false, on the nth matching record): the same positional failure for every write kind
def veto_kind(name, st, op, typ, mode="throw", **opts):
    kind(name + "_" + mode, "veto-" + mode, lambda K: dict(st, veto=dict(op=op, type=typ, nth=K, mode=mode)), **opts)
for mode in ("throw", "false"):
    veto_kind("v_c_set", cy(M + " SET m.v = -x RETURN x"), "update", "T", mode)
    veto_kind("v_c_create", cy("UNWIND range(1, %d) AS x CREATE (:C {k: 2000 + x})" % N), "create", "C", mode)
    veto_kind("v_c_create_rel", cy(M + " MATCH (o:T {k: 1001 + x}) CREATE (m)-[:R {w: x}]->(o)"), "create", "R", mode)
    veto_kind("v_c_merge", cy("UNWIND range(1, %d) AS x MERGE (m:M {k: 3000 + x})" % N), "create", "M", mode)
    veto_kind("v_c_delete", cy(M + " DETACH DELETE m"), "delete", "T", mode)
    veto_kind("v_s_update", sq("UPDATE T SET v = -1 WHERE k > 1000 AND k <= 1008"), "update", "T", mode)
    veto_kind("v_s_insert", sq("INSERT INTO C FROM SELECT k + 2000 AS k FROM T WHERE k > 1000 AND k <= 1008"), "create", "C", mode)
    veto_kind("v_s_delete", sq("DELETE VERTEX T WHERE k > 1000 AND k <= 1008"), "delete", "T", mode)
    veto_kind("v_s_edge", sq("CREATE EDGE R FROM (SELECT FROM T WHERE k = 1001) TO (SELECT FROM T WHERE k > 1001 AND k <= 1008) SET w = 1"), "create", "R", mode)
    veto_kind("v_ss", ss("; ".join("INSERT INTO C SET k = %d" % (2000 + i) for i in range(1, N + 1)) + ";"), "create", "C", mode)

# ---- A / C pools
A_SIMPLE_CY = ["MATCH (m:T {k: 1010}) SET m.s = 'A'", "CREATE (:C {k: 8001})-[:R {w: 1}]->(:C {k: 8002})", "MERGE (:M {k: 8003}) ",
               "MATCH (m:T {k: 1004}) REMOVE m.li", "MATCH (m:T {k: 1006}) SET m:Q"]
A_SIMPLE_SQL = ["UPDATE T SET s = 'A' WHERE k = 1010", "INSERT INTO C SET k = 8004", "CREATE VERTEX C SET k = 8005", "DELETE VERTEX T WHERE k = 1010",
                "UPDATE U SET w = 2 WHERE u = 9", "CREATE EDGE S FROM (SELECT FROM T WHERE k = 1010) TO (SELECT FROM T WHERE k = 1009) SET w = 5"]
C_POOL = [cy("CREATE (:C {k: 9001})"), cy("MATCH (m:T {k: 1009}) SET m.s = 'C'"), sq("INSERT INTO C SET k = 9002"), sq("UPDATE T SET i = 7 WHERE k = 1010"),
          sq("UPDATE U SET w = 3 WHERE u = 9"), cy("MATCH (m:T {k: 1010}) DETACH DELETE m")]

def load_w1():
    ok = {}
    p = os.path.join(W1, "w1.arc.jsonl")
    if os.path.exists(p):
        for l in open(p):
            r = json.loads(l); ok[r["id"]] = bool(r.get("ok"))
    bad = re.compile(r"\.k\s*[=+]|REMOVE \w+\.k\b|SET \w+ = |FAIL|1 / |sqrt|size\(5\)")
    pool = []
    for l in open(os.path.join(W1, "w1.jsonl")):
        c = json.loads(l)
        if "fail" in c["tmpl"] or "invalid" in c["tmpl"] or not c["setup"]: continue
        if ok and not ok.get(c["id"]): continue
        if bad.search(c["q"]): continue
        if "DELETE" in c["q"] and not re.search(r"\(\w+:[AB]\b", c["q"]): continue
        pool.append(c)
    return pool

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "cases.jsonl")
    sd = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    rng = random.Random(sd)
    w1 = load_w1()
    cnt = collections.Counter(); cnt_lang = collections.Counter(); n = 0
    with open(out, "w") as o:
        for name, (mech, build, opts) in KINDS.items():
            posmap = opts.get("posmap", POS)
            poss = {"all": 1} if opts.get("once") else posmap
            for pos, K in poss.items():
                for action in ACTIONS:
                    for rep in range(reps):
                        r = rng.random(); seed_setup = ""
                        if r < .5 and w1:
                            c = rng.choice(w1); A = cy(c["q"]); seed_setup = c["setup"]
                        elif r < .7: A = cy(rng.choice(A_SIMPLE_CY))
                        else: A = sq(rng.choice(A_SIMPLE_SQL))
                        B = dict(build(K)); veto = B.pop("veto", None)
                        rels = opts.get("rels", "generic")
                        setup = ([seed_setup] if seed_setup else []) + [S_T, S_U]
                        if rels == "nondetach": setup.append("MATCH (a:T {k: %d}), (b:T {k: 1010}) CREATE (a)-[:S {w: 7}]->(b)" % (1000 + K))
                        elif rels == "e2": setup.append("MATCH (a:T {k: 1001}), (b:T {k: %d}) CREATE (a)-[:E2 {w: 0}]->(b)" % (1001 + K))
                        else: setup += RELS[rels]
                        stmts = [dict(A, role="A"), dict(B, role="B")]
                        if action in ("continue", "lambda"): stmts.append(dict(rng.choice(C_POOL), role="C"))
                        case = dict(id="t%05d" % n, tmpl=name, mech=mech, pos=pos, K=K, action=action, deferred=bool(opts.get("deferred")),
                                    setup=[dict(lang="opencypher", q=s) for s in setup], stmts=stmts)
                        if veto: case["veto"] = veto
                        o.write(json.dumps(case) + "\n"); n += 1
                        cnt[name.split("_")[0] + ":" + mech.split("-")[0].split("+")[0]] += 1; cnt_lang[B["lang"] + ("+veto" if veto else "")] += 1
    print("wrote", n, "cases to", out, "| A from w1 pool of", len(w1))
    print("by B language:", dict(cnt_lang))
    print("by kind family:mechanism:", dict(sorted(cnt.items())))
    print("by kind:", len(KINDS), "kinds;", "actions", ACTIONS)

main()
