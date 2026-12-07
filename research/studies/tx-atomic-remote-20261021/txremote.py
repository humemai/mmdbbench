#!/usr/bin/env python3
# REMOVE WHEN: the remote tx-atomicity check of 2026-10-21 is read and any finding filed or dropped
"""txremote.py http|bolt CASES.jsonl OUT.jsonl [--embedded OUT_EMBEDDED.jsonl] [--ids id,id|@file] [--sample N]
Runs the cases of ../tx-atomic-20261021/cases.jsonl against a server in TxAtomic's output shape and classes (ok | half-statement | lost-good | commit-refused |
b-no-error | error), plus "aborted" (the server rolled the whole transaction back itself after B failed; the final graph is the setup graph).
http: POST /api/v1/begin (header arcadedb-session-id) / command / commit / rollback.  bolt: neo4j driver 6.3.1, session.begin_transaction(), tx.run, tx.commit/rollback.
Reset, setup and the read-back of the graph are plain auto-commit calls on the same protocol; the schema prelude and non-Cypher setup go over HTTP.
Skipped: cases the embedded run classed error or b-no-error (--embedded), listener-veto cases, and over Bolt every case with a non-Cypher statement."""
import json, sys, os, time, random, collections, hashlib
import requests
HTTP = os.environ.get("HTTP", "http://127.0.0.1:12482/api/v1"); DB = "txa"; AUTH = ("root", "txapass123"); BOLT = os.environ.get("BOLT", "bolt://127.0.0.1:17690")
PRELUDE = ["CREATE VERTEX TYPE A IF NOT EXISTS", "CREATE VERTEX TYPE B IF NOT EXISTS", "CREATE VERTEX TYPE C IF NOT EXISTS", "CREATE VERTEX TYPE M IF NOT EXISTS",
    "CREATE VERTEX TYPE F IF NOT EXISTS", "CREATE VERTEX TYPE Q IF NOT EXISTS", "CREATE VERTEX TYPE T IF NOT EXISTS", "CREATE VERTEX TYPE U IF NOT EXISTS",
    "CREATE VERTEX TYPE V IF NOT EXISTS", "CREATE EDGE TYPE R IF NOT EXISTS", "CREATE EDGE TYPE S IF NOT EXISTS", "CREATE EDGE TYPE E2 IF NOT EXISTS",
    "CREATE PROPERTY U.u INTEGER", "CREATE PROPERTY U.w INTEGER", "ALTER PROPERTY U.w MAX 5", "CREATE INDEX ON U (u) UNIQUE",
    "CREATE PROPERTY V.p STRING", "ALTER PROPERTY V.p MANDATORY true", "CREATE PROPERTY V.q INTEGER", "CREATE INDEX ON E2 (`@out`, `@in`) UNIQUE"]
NQ = "MATCH (n) RETURN labels(n) AS l, properties(n) AS p"
RQ = "MATCH (a)-[r]->(b) RETURN labels(a) AS al, properties(a) AS ap, type(r) AS t, properties(r) AS rp, labels(b) AS bl, properties(b) AS bp"
SES = requests.Session(); SES.auth = AUTH

def canon(key, e):
    if isinstance(e, dict): return {k: canon(k, v) for k, v in sorted(e.items()) if not k.startswith("@")}
    if isinstance(e, list):
        l = [canon(key, x) for x in e]
        if key in ("l", "al", "bl"): l.sort(key=lambda x: json.dumps(x, sort_keys=True, separators=(",", ":")))
        return l
    return e
def js(x): return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def fmt(name, msg): return (name + ": " + str(msg).replace("\n", " "))[:200]
def minus(a, b):
    m = collections.Counter(b); out = []
    for s in a:
        if m[s] > 0: m[s] -= 1
        else: out.append(s)
    return out

class Http:
    """auto-commit calls and the session transaction over the HTTP API"""
    name = "http"
    def __init__(s): s.sid = None
    def _post(s, path, body=None, hdr=None):
        return SES.post(f"{HTTP}/{path}/{DB}", json=body, headers=hdr or {}, timeout=60)
    def auto(s, lang, q, query=False):
        r = s._post("query" if query else "command", {"language": lang, "command": q})
        if r.status_code != 200: raise RuntimeError(fmt("HTTP%d" % r.status_code, r.text))
        return r.json().get("result", [])
    def begin(s):
        r = s._post("begin"); assert r.status_code == 204, r.text; s.sid = r.headers["arcadedb-session-id"]
    def run(s, st, query=False, in_tx=True):
        lang = st["lang"]; q = st["q"]; api = st.get("api", "plain")
        body = {"language": lang, "command": q}
        if api == "map": body["params"] = st["params"]
        r = s._post("query" if query else "command", body, {"arcadedb-session-id": s.sid})
        if r.status_code != 200:
            try: j = r.json(); e = fmt(j.get("exception", "").split(".")[-1], j.get("detail") or j.get("error"))
            except Exception: e = fmt("HTTP%d" % r.status_code, r.text)
            return None, e
        return r.json().get("result", []), None
    def commit(s):
        r = s._post("commit", hdr={"arcadedb-session-id": s.sid})
        if r.status_code != 204:
            try: j = r.json(); return fmt(j.get("exception", "").split(".")[-1], j.get("detail") or j.get("error"))
            except Exception: return fmt("HTTP%d" % r.status_code, r.text)
    def rollback(s):
        r = s._post("rollback", hdr={"arcadedb-session-id": s.sid})
        if r.status_code != 204: return fmt("HTTP%d" % r.status_code, r.text)
    def graph(s, in_tx=False):
        out = []
        for q, tag in ((NQ, "N "), (RQ, "R ")):
            if in_tx:
                rows, e = s.run({"lang": "opencypher", "q": q}, query=True)
                if e: raise RuntimeError(e)
            else: rows = s.auto("opencypher", q, query=True)
            out += [tag + js(canon("", r)) for r in rows]
        return sorted(out)
    def close(s): pass

class Bolt:
    name = "bolt"
    def __init__(s):
        import neo4j; s.neo4j = neo4j
        s.drv = neo4j.GraphDatabase.driver(BOLT, auth=AUTH); s.http = Http(); s.tx = None; s.ses = None
    def auto(s, lang, q, query=False):
        if lang != "opencypher": return s.http.auto(lang, q, query)
        with s.drv.session(database=DB) as se: return [r.data() for r in se.run(q)]
    def begin(s): s.ses = s.drv.session(database=DB); s.tx = s.ses.begin_transaction()
    def run(s, st, query=False, in_tx=True):
        try:
            res = s.tx.run(st["q"], **(st.get("params") or {})); return [r.data() for r in res], None
        except Exception as e: return None, fmt(type(e).__name__, e)
    def commit(s):
        try: s.tx.commit()
        except Exception as e: return fmt(type(e).__name__, e)
    def rollback(s):
        try: s.tx.rollback()
        except Exception as e: return fmt(type(e).__name__, e)
    def graph(s, in_tx=False):
        out = []
        for q, tag in ((NQ, "N "), (RQ, "R ")):
            if in_tx:
                rows, e = s.run({"q": q})
                if e: raise RuntimeError(e)
            else: rows = s.auto("opencypher", q)
            out += [tag + js(canon("", r)) for r in rows]
        return sorted(out)
    def finish(s):
        try:
            if s.tx is not None: s.tx.close()
        except Exception: pass
        try:
            if s.ses is not None: s.ses.close()
        except Exception: pass
        s.tx = s.ses = None
    def close(s): s.drv.close()

def variant(be, c, with_b):
    v = dict(setup_err=None, pre=None, in_tx=None, fin=None, a=None, b=None, c=None, aborted=False, b_effects=False, commit_err=None, graph_err=None, abort_err=None)
    action = c["action"]
    try:
        be.auto("opencypher", "MATCH (n) DETACH DELETE n")
        for s in c["setup"]: be.auto(s["lang"], s["q"])
        v["pre"] = be.graph()
    except Exception as e: v["setup_err"] = fmt(type(e).__name__, e); return v
    be.begin()
    try:
        for st in c["stmts"]:
            role = st["role"]
            if role == "B" and not with_b: continue
            if role == "C" and action == "rollback": continue
            if v["aborted"]: break
            if role == "B":
                before = None
                try: before = be.graph(True)
                except Exception as e: v["graph_err"] = "pre-B read: " + str(e); break
                rows, err = be.run(st)
                v["b"] = dict(threw=err is not None, err=err or "", rows=len(rows or []))
                try: v["in_tx"] = be.graph(True); v["b_effects"] = before != v["in_tx"]
                except Exception as e: v["aborted"] = True; v["abort_err"] = str(e)
            else:
                rows, err = be.run(st)
                v["a" if role == "A" else "c"] = dict(threw=err is not None, err=err or "")
        if action == "rollback":
            e = be.rollback()
            if e and not v["aborted"]: v["commit_err"] = "rollback: " + e
        elif not v["aborted"]: v["commit_err"] = be.commit()
        else:
            v["commit_err"] = None  # embedded does not try to commit an aborted transaction
            v["abort_commit"] = be.commit() if be.name == "http" else None
    finally:
        if hasattr(be, "finish"): be.finish()
    try: v["fin"] = be.graph()
    except Exception as e: v["graph_err"] = fmt(type(e).__name__, e)
    return v

def head(l): return [x[:220] for x in l[:3]]
def classify(c, be):
    action = c["action"]; deferred = bool(c.get("deferred"))
    full = variant(be, c, True); base = None if action == "rollback" else variant(be, c, False)
    o = {k: c.get(k, "") for k in ("id", "tmpl", "mech", "pos", "action")}; note = ""; exp = None
    thr = lambda v, k: v[k] is not None and v[k]["threw"]
    if full["setup_err"] or (base and base["setup_err"]): cls = "error"; note = "setup: " + (full["setup_err"] or base["setup_err"])
    elif full["graph_err"] or (base and base["graph_err"]) or full["fin"] is None or (base and base["fin"] is None):
        cls = "error"; note = "graph: %s / %s" % (full["graph_err"], base and base["graph_err"])
    elif thr(full, "a") or thr(full, "c") or (base and (thr(base, "a") or thr(base, "c"))):
        cls = "error"; note = "A or C failed: " + (("A " + full["a"]["err"]) if thr(full, "a") else ("C " + full["c"]["err"]) if thr(full, "c") else "base " + ((base["a"] or base["c"])["err"]))
    elif full["b"] is None and not full["aborted"]: cls = "error"; note = "B did not run"
    elif full["b"] is not None and not full["b"]["threw"] and not deferred: cls = "b-no-error"
    else:
        exp = full["pre"] if base is None else base["fin"]
        if full["aborted"]:
            cls = "aborted" if full["fin"] == full["pre"] else "half-statement"; note = "server rolled the whole transaction back: " + (full["abort_err"] or "")[:120]
            if cls == "aborted" and exp == full["pre"]: cls = "aborted-same"   # nothing to lose: the expected graph is the setup graph
        elif full["commit_err"]:
            if full["fin"] == full["pre"]: cls = "commit-refused"
            else: cls = "half-statement"; note = "commit refused but the graph differs from the setup after rollback"
        else:
            extra = minus(full["fin"], exp); missing = minus(exp, full["fin"])
            cls = "half-statement" if extra else "lost-good" if missing else "ok"
            if extra: o["extra"] = head(extra)
            if missing: o["missing"] = head(missing)
            if extra and missing: note = "also missing %d" % len(missing)
    o["class"] = cls
    if note: o["note"] = note
    o["aborted"] = full["aborted"]
    if full["b"]: o.update(b_threw=full["b"]["threw"], b_err=full["b"]["err"], b_rows=full["b"]["rows"], b_effects=full["b_effects"])
    if full["commit_err"]: o["commit_err"] = full["commit_err"]
    if full.get("abort_commit"): o["abort_commit_err"] = full["abort_commit"]
    if exp is not None and full["fin"] is not None: o["graph_sizes"] = "setup %d expected %d final %d" % (len(full["pre"]), len(exp), len(full["fin"]))
    if full["fin"] is not None: o["fin_sha"] = hashlib.sha1(js(full["fin"]).encode()).hexdigest()[:10]
    if exp is not None: o["exp_sha"] = hashlib.sha1(js(exp).encode()).hexdigest()[:10]
    return o

def main():
    a = sys.argv[1:]; proto, cases_p, out_p = a[0], a[1], a[2]
    opt = {a[i]: a[i + 1] for i in range(3, len(a) - 1, 2)}
    cases = [json.loads(l) for l in open(cases_p) if l.strip()]
    emb = {}
    if "--embedded" in opt:
        for l in open(opt["--embedded"]):
            r = json.loads(l)
            if "class" in r: emb[r["id"]] = r
    cases = [c for c in cases if "veto" not in c and (not emb or emb.get(c["id"], {}).get("class") not in ("error", "b-no-error", None))]
    if proto == "bolt": cases = [c for c in cases if all(s["lang"] == "opencypher" and s.get("api", "plain") != "execute" for s in c["stmts"])]
    if "--ids" in opt:
        ids = set(open(opt["--ids"][1:]).read().split()) if opt["--ids"].startswith("@") else set(opt["--ids"].split(","))
        cases = [c for c in cases if c["id"] in ids]
    if "--sample" in opt:   # stratified: N cases per (mech, pos, action) stratum
        random.seed(7); g = collections.defaultdict(list)
        for c in cases: g[(c["mech"], c["pos"], c["action"])].append(c)
        cases = [x for k in sorted(g) for x in random.sample(g[k], min(int(opt["--sample"]), len(g[k])))]
    for s in PRELUDE:
        r = SES.post(f"{HTTP}/command/{DB}", json={"language": "sql", "command": s}, timeout=60)
    be = Http() if proto == "http" else Bolt()
    t0 = time.time(); n = 0
    with open(out_p, "w") as out:
        out.write(json.dumps({"engine": proto, "cases": len(cases)}) + "\n")
        for c in cases:
            try: o = classify(c, be)
            except Exception as e: o = dict(id=c["id"], tmpl=c["tmpl"], mech=c["mech"], pos=c["pos"], action=c["action"], **{"class": "error", "note": "harness: " + fmt(type(e).__name__, e)})
            out.write(json.dumps(o) + "\n"); n += 1
            if n % 50 == 0: out.flush(); print(proto, n, "of", len(cases), "%.0fs" % (time.time() - t0), flush=True)
    print("done", proto, n, "%.0fs" % (time.time() - t0)); be.close()
main()
