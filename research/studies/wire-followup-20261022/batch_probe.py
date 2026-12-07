# REMOVE WHEN: the wire-followup drafts are filed or dropped. batch_probe.py PORT: #10549 neighbours (Cypher pipeline batches of 100 rows), the HTTP batch endpoint (/api/v1/batch) at its
# size/commit/expected* parameters, failure at line k and mixed record types, and SQL scripts / multi-row INSERT with a failing statement; every batch result is compared with the same
# statements run one by one. Lines start with OK or DIFF; DIFF is a result that differs from the one-by-one reference or from what the response claims.
import sys, os, json, base64, urllib.request, urllib.error, re
PORT = int(sys.argv[1]); PW = os.environ["PW"]; AUTH = "Basic " + base64.b64encode(f"root:{PW}".encode()).decode(); DIFFS = []
def req(method, path, body=None, ctype="application/json", raw=None, timeout=300):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}" + path, method=method, data=data, headers={"Authorization": AUTH, "Content-Type": ctype})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as x: return x.status, x.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except Exception as e: return -1, f"{type(e).__name__}: {e}"
def srv(c): return req("POST", "/api/v1/server", {"command": c})
def cmd(db, q, lang="sql"): return req("POST", f"/api/v1/command/{db}", {"language": lang, "command": q})
def qry(db, q, lang="sql"):
    s, b = req("POST", f"/api/v1/query/{db}", {"language": lang, "command": q})
    try: return json.loads(b)["result"] if s == 200 else None
    except Exception: return None
def mkdb(n, types=True):
    srv(f"drop database {n}"); srv(f"create database {n}")
    if types:
        for t in ("P", "Q"): cmd(n, f"create vertex type {t}")
        for t in ("K", "L"): cmd(n, f"create edge type {t}")
def cnt(db, t):
    r = qry(db, f"select count(*) as c from {t}"); return r[0]["c"] if r else 0
def sig(db): return tuple(cnt(db, t) for t in ("P", "Q", "K", "L"))
def rep(ok, line):
    print(("OK   " if ok else "DIFF ") + line); sys.stdout.flush()
    if not ok: DIFFS.append(line)
def gen(N, E):
    v = [{"@type": "vertex", "@class": "P" if i % 2 == 0 else "Q", "@id": f"v{i}", "i": i, "s": f"s{i}"} for i in range(N)]
    e = [{"@type": "edge", "@class": "K" if j % 3 else "L", "@from": f"v{j % N}", "@to": f"v{(j * 7 + 1) % N}", "w": j} for j in range(E)]
    return v, e
def jl(lines): return ("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines) + "\n").encode()
def reference(N, E):
    mkdb("ref"); v, e = gen(N, E); rid = {}
    for x in v:
        s, b = cmd("ref", f"create vertex {x['@class']} set i = {x['i']}, s = '{x['s']}'"); rid[x["@id"]] = json.loads(b)["result"][0]["@rid"]
    for x in e: cmd("ref", f"create edge {x['@class']} from {rid[x['@from']]} to {rid[x['@to']]} set w = {x['w']}")
    d = (sig("ref"), qry("ref", "select sum(i) as a from (select i from P)")[0]["a"] if cnt("ref", "P") else 0, qry("ref", "select sum(w) as a from (select w from K)")[0]["a"] if cnt("ref", "K") else 0); return d
def state(db):
    return (sig(db), qry(db, "select sum(i) as a from (select i from P)")[0]["a"] if cnt(db, "P") else 0, qry(db, "select sum(w) as a from (select w from K)")[0]["a"] if cnt(db, "K") else 0)
def batch(db, lines, params=""):
    s, b = req("POST", f"/api/v1/batch/{db}" + ("?" + params if params else ""), ctype="application/x-ndjson", raw=jl(lines))
    try: j = json.loads(b)
    except Exception: j = {}
    return s, j, b
# ---------------- HTTP batch endpoint
for N, E in ((100, 150), (99, 149), (101, 151)):
    ref = reference(N, E); v, e = gen(N, E); print(f"== HTTP batch endpoint N={N} vertices E={E} edges; reference (one by one) = {ref}")
    mkdb("bt"); s, j, b = batch("bt", v + e); st = state("bt")
    rep(s == 200 and st == ref and j.get("verticesCreated") == N and j.get("edgesCreated") == E, f"N={N} default params -> {s} v={j.get('verticesCreated')} e={j.get('edgesCreated')} state==ref {st == ref}")
    if N != 100: continue
    cases = [("vertexBatchSize", x) for x in (-1, 0, 1, N - 1, N, N + 1)] + [("batchSize", x) for x in (-1, 0, 1, E - 1, E, E + 1)] + [("commitEvery", x) for x in (-1, 0, 1, E - 1, E, E + 1)] \
        + [("expectedRecords", x) for x in (N + E - 1, N + E, N + E + 1)] + [("expectedVertexCount", x) for x in (N - 1, N, N + 1)] + [("expectedEdgeCount", x) for x in (E - 1, E, E + 1)]
    for k, x in cases:
        mkdb("bt"); s, j, b = batch("bt", v + e, f"{k}={x}"); st = state("bt"); tot = sum(st[0][:2]), sum(st[0][2:])
        claimed = (j.get("verticesCreated"), j.get("edgesCreated"))
        if s == 200: ok = st == ref and claimed == (N, E)
        else: ok = True  # a refusal: judged below by whether the database holds what the answer claims
        rep(ok, f"{k}={x:>4} -> {s} claimed v/e={claimed} db v/e={tot} state==ref {st == ref}" + ("" if s == 200 else f" err={re.sub(r'\\s+', ' ', b)[:230]!r}"))
        if s != 200 and claimed != (None, None) and claimed != tot: rep(False, f"   {k}={x}: refusal counters {claimed} differ from the database {tot}")
    print(f"== failure at line k of {N + E} (vertexBatchSize default and 50, commitEvery default and 40)")
    for kind in ("malformed", "unknown-from", "unknown-type", "edge-first"):
        for pos in (1, 50, 99, 100, 101, 102, 150, 249, 250):
            for par in ("", "vertexBatchSize=50", "commitEvery=40"):
                lines = list(v + e)
                if kind == "malformed": lines[pos - 1] = "{bad json"
                elif kind == "unknown-from":
                    if pos <= N: continue
                    lines[pos - 1] = {"@type": "edge", "@class": "K", "@from": "nope", "@to": "v1", "w": -1}
                elif kind == "unknown-type":
                    if pos > N: continue
                    lines[pos - 1] = {"@type": "vertex", "@class": "NoSuchType", "@id": f"v{pos - 1}", "i": -1}
                elif kind == "edge-first":
                    if pos != 50: continue
                    lines = [e[0]] + lines  # an edge before its vertices: the format says vertices first
                mkdb("bt"); s, j, b = batch("bt", lines, par); st = state("bt"); tot = sum(st[0][:2]), sum(st[0][2:]); claimed = (j.get("verticesCreated"), j.get("edgesCreated"))
                lie = s != 200 and claimed != (None, None) and claimed != tot
                ok200 = not (s == 200 and kind in ("malformed", "unknown-from", "unknown-type"))
                rep(not lie and ok200, f"{kind:12s} line {pos:3d} {par or 'default':18s} -> {s} claimed={claimed} db={tot}" + ("" if s == 200 else f" err={b[:90]!r}") + ("  <- counters differ from the database" if lie else "") + ("  <- 200 for a corrupt payload" if not ok200 else ""))
    print("== existing RIDs: second request edges to RIDs of the first")
    mkdb("bt"); s, j, b = batch("bt", v[:10]); rids = [x["@rid"] for x in qry("bt", "select @rid from P")] + [x["@rid"] for x in qry("bt", "select @rid from Q")]
    s2, j2, b2 = batch("bt", [{"@type": "vertex", "@class": "Q", "@id": "n", "i": 99}, {"@type": "edge", "@class": "K", "@from": rids[0], "@to": "n"}, {"@type": "edge", "@class": "L", "@from": "n", "@to": rids[1]}, {"@type": "edge", "@class": "K", "@from": rids[2], "@to": rids[3]}])
    rep(s2 == 200 and (j2.get("edgesCreated"), cnt("bt", "K"), cnt("bt", "L")) == (3, 2, 1), f"mixed temp id and RID endpoints -> {s2} {b2[:140]!r} K={cnt('bt', 'K')} L={cnt('bt', 'L')}")
# ---------------- SQL: scripts and multi-row INSERT with a failing statement, vs one by one
print("== SQL: failing statement at position k of N inserts (unique index on T.k; duplicate at k)")
def sqltest(N, k, mode):
    srv("drop database st"); srv("create database st"); cmd("st", "create document type T"); cmd("st", "create property T.k integer"); cmd("st", "create index on T (k) unique")
    stm = [f"insert into T set k = {i}" for i in range(1, N + 1)]; stm[k - 1] = f"insert into T set k = {1 if k > 1 else 2}"  # duplicate of 1 (or of 2 when k == 1 and N > 1)
    if k == 1: stm[1] = "insert into T set k = 2"
    if mode == "one-by-one":
        for x in stm: cmd("st", x)
        return cnt("st", "T")
    if mode == "script": s, b = cmd("st", "\n".join(x + ";" for x in stm), "sqlscript")
    elif mode == "script-begin": s, b = cmd("st", "begin;\n" + "\n".join(x + ";" for x in stm) + "\ncommit;", "sqlscript")
    elif mode == "content":
        rows = [{"k": i} for i in range(1, N + 1)]; rows[k - 1] = {"k": 1 if k > 1 else 2}
        s, b = cmd("st", "insert into T content " + json.dumps(rows))
    return cnt("st", "T"), s
for N in (99, 100, 101):
    for k in (1, 50, 99, 100, 101):
        if k > N: continue
        one = sqltest(N, k, "one-by-one")
        for mode in ("script", "script-begin", "content"):
            c, s = sqltest(N, k, mode)
            exp = {"one-by-one": one, "script": one, "script-begin": 0, "content": 0}[mode]  # a BEGIN..COMMIT script and one multi-row statement are atomic; a plain script is a series of autocommits
            rep(c == exp, f"N={N} dup at {k:3d} {mode:12s} -> http {s}, rows after {c}, expected {exp} (one by one leaves {one})")
# ---------------- Cypher: #10549 neighbours
print("== Cypher (#10549 neighbours), rows N around the pipeline batch of 100; with and without the identity OPTIONAL MATCH")
IDO = "OPTIONAL MATCH (:NoMatch) WHERE false WITH * "
def cy(db, q):
    s, b = cmd(db, q, "opencypher")
    try: return s, json.loads(b).get("result")
    except Exception: return s, None
for N in (1, 99, 100, 101, 102, 199, 200, 201):
    for ido in ("", IDO):
        tag = f"N={N:3d} {'identity-opt ' if ido else 'plain        '}"
        mkdb("cy", False)
        s, r = cy("cy", f"UNWIND range(1, {N}) AS i CREATE (:A {{i: i}})-[:rt]->(n:B {{i: i}}) WITH n {ido}OPTIONAL MATCH ()-[x:rt]->(n) RETURN count(x) AS c, count(*) AS rows"); rep(r is not None and r[0]["c"] == N and r[0]["rows"] == N, f"{tag}10515 CREATE then OPTIONAL MATCH -> {s} {r}")
        mkdb("cy", False)
        s, r = cy("cy", f"UNWIND range(1, {N}) AS i MERGE (a:A {{i: i}}) MERGE (n:B {{i: i}}) MERGE (a)-[:rt]->(n) WITH n {ido}OPTIONAL MATCH ()-[x:rt]->(n) RETURN count(x) AS c, count(*) AS rows"); rep(r is not None and r[0]["c"] == N and r[0]["rows"] == N, f"{tag}10515 MERGE x3 then OPTIONAL MATCH -> {s} {r}")
        mkdb("cy", False); cy("cy", f"UNWIND range(1, {N}) AS i CREATE (:S {{i: i}})-[:R]->(:T {{k: 1}})")
        s, r = cy("cy", f"MATCH p=(a:S)-[:R]->(b:T) {ido}SET b.v = 1 REMOVE b.k RETURN p")
        bad = 0 if r is None else sum(1 for row in r if (lambda p: not (p and True))(row.get("p")))
        s2, r2 = cy("cy", f"MATCH p=(a:S)-[:R]->(b:T) {ido}SET b.w = 2 REMOVE b.v WITH p, b RETURN count(*) AS c, sum(CASE WHEN last(nodes(p)).w = 2 AND last(nodes(p)).v IS NULL AND b.w = 2 THEN 1 ELSE 0 END) AS good")
        rep(r2 is not None and r2[0]["c"] == N and r2[0]["good"] == N and r is not None and len(r) == N, f"{tag}10513 write through b, path var sees it -> {s}/{s2} rows={None if r is None else len(r)} {r2}")
        mkdb("cy", False); cy("cy", f"UNWIND range(1, {N}) AS i CREATE (:N {{i: i}})-[:R]->(:N {{i: -i}})")
        s, r = cy("cy", f"MATCH p=(n0:N)-[*1..1]->() {ido}CALL (n0, p) {{ DETACH DELETE n0 UNWIND [1] AS x CREATE (:X) RETURN collect(x) AS rows }} UNWIND rows AS r RETURN count(*) AS resultRows")
        nx = qry("cy", "select count(*) as c from X"); nn = qry("cy", "select count(*) as c from N")
        rep(r is not None and r[0]["resultRows"] == N and nx and nx[0]["c"] == N and nn and nn[0]["c"] == N, f"{tag}10512 correlated delete over *1..1 -> {s} {r} X={nx and nx[0]['c']} N-left={nn and nn[0]['c']} (expected {N}/{N}/{N})")
        # per-row one by one reference of the delete: delete each n0 separately
        if ido == "" and N in (100, 101):
            mkdb("cy2", False); cy("cy2", f"UNWIND range(1, {N}) AS i CREATE (:N {{i: i}})-[:R]->(:N {{i: -i}})")
            for i in range(1, N + 1): cy("cy2", f"MATCH (n0:N {{i: {i}}})-[:R]->() DETACH DELETE n0 CREATE (:X)")
            nx2 = qry("cy2", "select count(*) as c from X")[0]["c"]; nn2 = qry("cy2", "select count(*) as c from N")[0]["c"]; rep(nx2 == N and nn2 == N, f"{tag}10512 one by one: X={nx2} N-left={nn2}")
print("== unknown class: full answer (the HTTP status and body of a payload the server cannot place, and what stays committed)")
for what, pos, ln in (("vertex @class NoSuchType at line 50", 50, {"@type": "vertex", "@class": "NoSuchType", "@id": "v49", "i": -1}), ("edge @class NoSuchEdge at line 150", 150, {"@type": "edge", "@class": "NoSuchEdge", "@from": "v1", "@to": "v2"})):
    mkdb("bt"); v, e = gen(100, 150); lines = list(v + e); lines[pos - 1] = ln; s_, j_, b_ = batch("bt", lines); print(f"   {what}: HTTP {s_} body={re.sub(chr(10), ' ', b_)[:700]}"); print("   database after:", sig("bt"))
print(f"\nSUMMARY: {len(DIFFS)} DIFF lines")
