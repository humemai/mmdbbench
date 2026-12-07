#!/usr/bin/env python3 -I
"""srvdiff.py: the same statements against two ArcadeDB HTTP servers (native image vs JVM, both 26.10.2), compared row for row.

  srvdiff.py ops SET                 write out/SET.ops.jsonl (setup + statements; identical for both servers)
  srvdiff.py run SET SERVER [--only IDS_FILE] [--limit N]   run the ops against SERVER (native|jvm) -> out/SET.SERVER.jsonl (or .rerun.jsonl)
  srvdiff.py compare SET             out/SET.{native,jvm}[.rerun].jsonl -> out/SET.diff.jsonl + one summary line on stdout
Sets: sqlT sqlI sqlB (SQL differential, 7f65a6e642 generator: typed / indexed / 30k rows), cy (openCypher differential), fn (every SQL function x argument
shapes), mt (every SQL method x values x argument shapes), ro (the read-only door), misc (reflection-sensitive features), srv (server commands/endpoints),
proc (Cypher procedures), vec (vector index), ts (time series).
Everything is stdlib only. A record keeps the HTTP status, the exception class, a canonical form of the result (order-insensitive unless the op is ordered)
and the first 600 characters of the body.
"""
import base64, glob, hashlib, http.client, json, os, re, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = HERE + '/out'
TAG = os.environ.get('NSD_TAG', '')   # '' = 26.10.2 images; 'M' = newest main snapshot images (files out/SETM.*)
REPRO = os.path.dirname(HERE)
PW = 'playwithdata123'
PORTS = {'native': int(os.environ.get('NSD_NATIVE_PORT', 30480)), 'jvm': int(os.environ.get('NSD_JVM_PORT', 31480))}
SQLDIFF = REPRO + '/sql-diff-20261017'
CYDIFF = REPRO + '/cypher-diff-20261017'

# ---------------------------------------------------------------------------------------------------- HTTP

class Srv:
    def __init__(self, name, tmo=40):
        self.name, self.port, self.tmo, self.c = name, PORTS[name], tmo, None
        self.auth = 'Basic ' + base64.b64encode(('root:' + PW).encode()).decode()

    def req(self, method, path, body=None):
        data, h = None, {'Authorization': self.auth}
        if body is not None:
            data = json.dumps(body).encode(); h['Content-Type'] = 'application/json'
        for attempt in (0, 1):
            try:
                if self.c is None: self.c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=self.tmo)
                self.c.request(method, path, data, h); r = self.c.getresponse(); raw = r.read(); break
            except (http.client.RemoteDisconnected, BrokenPipeError, ConnectionResetError) as e:
                self.c = None
                if attempt == 1: return 'EXC', {'exception': type(e).__name__, 'detail': str(e)[:200]}
            except Exception as e:
                self.c = None
                return 'EXC', {'exception': type(e).__name__, 'detail': str(e)[:200]}
        txt = raw.decode('utf-8', 'replace')
        try: js = json.loads(txt)
        except Exception: js = {'_raw': txt[:3000]}
        return r.status, js

def do(srv, op):
    k, db = op['k'], op.get('db')
    if k in ('q', 'c'):
        body = {'language': op.get('lang', 'sql'), 'command': op['cmd']}
        if op.get('params'): body['params'] = op['params']
        body.update(op.get('extra', {}))
        return srv.req('POST', '/api/v1/%s/%s' % ('query' if k == 'q' else 'command', db), body)
    if k == 's': return srv.req('POST', '/api/v1/server', {'command': op['cmd']})
    if k == 'g': return srv.req('GET', op['path'])
    if k == 'gq': return srv.req('GET', '/api/v1/query/%s/%s/%s' % (db, op.get('lang', 'sql'), urllib.parse.quote(op['cmd'], safe='')))
    if k == 'p': return srv.req('POST', op['path'], op['body'])
    raise ValueError(k)

# ---------------------------------------------------------------------------------------------------- canonical form

VOLATILE = re.compile(r'(?i)(time|date|uptime|size|bytes|memory|mem|heap|thread|build|pid|uuid|elapsed|cpu|load|free|used|total|max|count$|^id$|version|stamp|pool|queue|rss|started|duration|ms$|address|port|host|name$)')

def norm(v, mask=False, key=None):
    if isinstance(v, bool) or v is None: return v
    if isinstance(v, int):
        return '#' if (mask and key and VOLATILE.search(key)) else v
    if isinstance(v, float):
        if mask and key and VOLATILE.search(key): return '#'
        if v == v and abs(v) < 2 ** 53 and v == int(v): return int(v)
        return float('%.9g' % v) if v == v and abs(v) != float('inf') else str(v)
    if isinstance(v, str):
        return '#' if (mask and key and VOLATILE.search(key) and not key.endswith('name')) else v
    if isinstance(v, list): return [norm(x, mask, key) for x in v]
    if isinstance(v, dict): return {k: norm(x, mask, k) for k, x in v.items()}
    return str(v)

def canon(st, js, op):
    c = canon0(st, js, op)
    return re.sub(r'"@rid": "#[0-9:-]+"', '"@rid": "#"', c) if op.get('norid') else c

def canon0(st, js, op):
    if st != 200:
        return 'ERR:%s:%s' % (st, js.get('exception') if isinstance(js, dict) else None)
    mask = bool(op.get('mask'))
    if isinstance(js, dict) and isinstance(js.get('result'), list) and not op.get('whole'):
        rows = [json.dumps(norm(r, mask), sort_keys=True, ensure_ascii=False) for r in js['result']]
        if not op.get('ordered'): rows.sort()
        return 'OK:%d:' % len(rows) + '\n'.join(rows)
    return 'OKB:' + json.dumps(norm(js, mask), sort_keys=True, ensure_ascii=False)

def record(op, st, js):
    c = canon(st, js, op)
    d = js.get('detail') if isinstance(js, dict) else None
    raw = json.dumps(js, ensure_ascii=False)[:600]
    return {'id': op['id'], 'st': st, 'exc': js.get('exception') if isinstance(js, dict) else None, 'detail': (d or '')[:300] if isinstance(d, str) else None,
            'canon': c if len(c) < 20000 else 'H:' + str(len(c)) + ':' + hashlib.sha1(c.encode()).hexdigest(), 'raw': raw}

# ---------------------------------------------------------------------------------------------------- op builders

def jl(p): return [json.loads(l) for l in open(p) if l.strip()]
_n = [0]
def op(k, cmd=None, db=None, cat='x', **kw):
    _n[0] += 1
    o = {'id': kw.pop('id', None) or '%s%05d' % (cat, _n[0]), 'k': k, 'cat': cat}
    if cmd is not None: o['cmd'] = cmd
    if db: o['db'] = db
    o.update(kw); return o
def pre(db):  # not compared
    return [op('s', 'drop database ' + db, cat='pre', id='pre-drop-' + db, ignore=1), op('s', 'create database ' + db, cat='setup', id='setup-create-' + db)]
def script_ops(db, stmts, cat='setup', lang='sqlscript', per=1):
    return [op('c', ';\n'.join(stmts[i:i + per]) + ';', db, cat, lang=lang) for i in range(0, len(stmts), per)]
def load_rows(db, typ, rows, cat='setup', per=200):
    out = []
    for i in range(0, len(rows), per):
        chunk = rows[i:i + per]
        params = {'p%d' % j: {k: v for k, v in r.items() if v is not None} for j, r in enumerate(chunk)}
        out.append(op('c', ';\n'.join('INSERT INTO %s CONTENT :p%d' % (typ, j) for j in range(len(chunk))) + ';', db, cat, lang='sqlscript', params=params))
    return out
SQL_SCHEMA = [('T', ['id:LONG', 'i:INTEGER', 'l:LONG', 'd:DOUBLE', 's:STRING', 'b:BOOLEAN', 'g:INTEGER']), ('U', ['id:LONG', 'k:INTEGER', 'v:DOUBLE', 'w:STRING'])]

def build_sql(variant):
    big = variant == 'B'
    db = 'sql' + variant
    data = json.load(open(SQLDIFF + '/out-7f65a6e642/' + ('data_big.json' if big else 'data.json')))
    qs = jl(SQLDIFF + '/out-7f65a6e642/' + ('queries_big.jsonl' if big else 'queries.jsonl'))
    ops = pre(db)
    for t, cols in SQL_SCHEMA:
        ops.append(op('c', 'CREATE DOCUMENT TYPE ' + t, db, 'setup'))
        for c in cols: ops.append(op('c', 'CREATE PROPERTY %s.%s' % (t, c.split(':')[0]) + ' ' + c.split(':')[1], db, 'setup'))
        if variant == 'I':
            ops.append(op('c', 'CREATE INDEX ON %s (id) UNIQUE' % t, db, 'setup'))
            for c in cols[1:]: ops.append(op('c', 'CREATE INDEX ON %s (%s) NOTUNIQUE' % (t, c.split(':')[0]), db, 'setup'))
    for t, _ in SQL_SCHEMA: ops += load_rows(db, t, data[t])
    for t, _ in SQL_SCHEMA: ops.append(op('q', 'SELECT count(*) AS n FROM ' + t, db, 'setup', id='setup-count-' + t))
    for q in qs: ops.append(op('q', q['q'], db, q.get('tmpl', 'sql'), id='sql%s-%s' % (variant, q['id']), ordered=bool(q.get('ordered'))))
    return ops

def build_cy():
    db = 'cy'
    ops = pre(db)
    ops += [op('c', s, db, 'setup') for s in [
        'CREATE VERTEX TYPE N', 'CREATE PROPERTY N.id LONG', 'CREATE PROPERTY N.g LONG', 'CREATE PROPERTY N.i LONG', 'CREATE PROPERTY N.f DOUBLE', 'CREATE PROPERTY N.s STRING',
        'CREATE PROPERTY N.b BOOLEAN', 'CREATE PROPERTY N.li LIST', 'CREATE PROPERTY N.ls LIST', 'CREATE INDEX ON N (id) UNIQUE',
        'CREATE EDGE TYPE R', 'CREATE PROPERTY R.w LONG', 'CREATE PROPERTY R.t STRING', 'CREATE EDGE TYPE R2']]
    ops += load_rows(db, 'N', jl(CYDIFF + '/data_syn/syn_nodes.jsonl'))
    edges = jl(CYDIFF + '/data_syn/syn_edges.jsonl')
    for i in range(0, len(edges), 100):
        ch = edges[i:i + 100]; params = {}; st = []
        for j, e in enumerate(ch):
            params['a%d' % j], params['b%d' % j] = e['src'], e['dst']
            sets = []
            for key in ('w', 't'):
                if e.get(key) is not None: params['%s%d' % (key, j)] = e[key]; sets.append('%s = :%s%d' % (key, key, j))
            st.append('CREATE EDGE %s FROM (SELECT FROM N WHERE id = :a%d) TO (SELECT FROM N WHERE id = :b%d)%s' % (e['type'], j, j, (' SET ' + ', '.join(sets)) if sets else ''))
        ops.append(op('c', ';\n'.join(st) + ';', db, 'setup', lang='sqlscript', params=params))
    ops.append(op('q', 'SELECT count(*) AS n FROM N', db, 'setup', id='setup-count-N')); ops.append(op('q', 'SELECT count(*) AS n FROM R', db, 'setup', id='setup-count-R'))
    for tag, f in (('a', 'queries.jsonl'), ('b', 'queries_b2.jsonl')):
        for q in jl(CYDIFF + '/out-7f65a6e642/' + f):
            if q['tmpl'].startswith('l_'): continue   # need the LDBC Person/KNOWS graph (100k edges); left out
            ops.append(op('q', q['q'], db, q['tmpl'], id='cy%s-%s' % (tag, q['id']), lang='opencypher', ordered=bool(q.get('ordered'))))
    return ops

FN_SHAPES = ["", "1", "'a'", "null", "[1,2,3]", "1,2", "'a','b'", "1.5,2.5", "[1,2],[2,3]", "[1.0,2.0,3.0],[3.0,2.0,1.0]", "'2026-10-22'", "'POINT(1 2)'",
             "'POINT(1 2)','POINT(3 4)'", "{'a':1}", "1,2,3", "'a','b','c'", "true", "'x',1,2", "[3,1,2],2", "'POLYGON((0 0,4 0,4 4,0 4,0 0))','POINT(1 1)'", "'1h',1000", "0.5,0.5,0.5"]
def build_fn():
    db = 'fn'; names = json.load(open(HERE + '/names.json'))
    ops = pre(db) + [op('c', 'CREATE DOCUMENT TYPE T', db, 'setup')]
    fns = [i['name'] for i in names['functions']]
    meta = json.load(open(HERE + '/meta-26102.json'))
    math = sorted({m['name'] for e in meta['reflection'] if e['type'] == 'java.lang.Math' for m in e['methods']})
    for n in fns:
        for s in FN_SHAPES: ops.append(op('q', 'SELECT %s(%s) AS r' % (n, s), db, 'fn:' + n))
    for n in math:   # reflective math_* functions
        for s in ("", "1", "2.5", "1,2", "-3", "10,3", "1.5,2.5", "'a'"): ops.append(op('q', 'SELECT math_%s(%s) AS r' % (n, s), db, 'math_' + n))
    return ops

MT_VALUES = ["'Hello World'", "42", "3.14", "[3,1,2]", "{'a':1,'b':2}", "null", "date('2026-10-22 13:45:10','yyyy-MM-dd HH:mm:ss')", "true", "''", "'héllo wörld 日本語 😀'", "[1,[2,3],'x']", "'a,b,,c'"]
MT_SHAPES = ["()", "(1)", "('a')", "(1,2)", "('l','L')", "('yyyy-MM-dd')", "('SHA-256')", "(2)", "('java.lang.Integer')", "('o')", "(0,3)", "('a','b','c')", "('MD5')", "('UTC')", "('NFD')", "('x', 'y')"]
def build_mt():
    db = 'mt'; names = json.load(open(HERE + '/names.json'))
    ops = pre(db) + [op('c', 'CREATE DOCUMENT TYPE T', db, 'setup')]
    for m in [i['name'] for i in names['methods']]:
        for v in MT_VALUES:
            for s in MT_SHAPES: ops.append(op('q', 'SELECT %s.%s%s AS r' % (v, m, s), db, 'mt:' + m))
    return ops

def build_ro():
    db = 'ro'
    ops = pre(db) + [op('c', s, db, 'setup') for s in ['CREATE VERTEX TYPE T', 'CREATE EDGE TYPE E', 'INSERT INTO T SET a = 1', 'INSERT INTO T SET a = 2, s = "x"']]
    ops.append(op('c', 'CREATE EDGE E FROM (SELECT FROM T WHERE a = 1) TO (SELECT FROM T WHERE a = 2)', db, 'setup'))
    sqls = """SELECT FROM T
SELECT count(*) AS n FROM T WHERE a IN (SELECT a FROM T)
EXPLAIN SELECT FROM T
PROFILE SELECT FROM T
SELECT FROM T LET $y = (SELECT FROM T)
INSERT INTO T SET a = 100
UPDATE T SET a = 101 WHERE a = 1
DELETE FROM T WHERE a = 99
CREATE VERTEX T SET a = 102
CREATE VERTEX TYPE V9
CREATE DOCUMENT TYPE D9
CREATE EDGE TYPE E9
CREATE PROPERTY T.z STRING
CREATE INDEX ON T (a) NOTUNIQUE
REBUILD INDEX *
CHECK DATABASE
ALIGN DATABASE
TRUNCATE TYPE D9
DROP TYPE D9
ALTER TYPE T CUSTOM x = 1
INSERT INTO T CONTENT {"a": 103}
UPDATE T SET a = 104 UPSERT WHERE a = 104
EXPLAIN INSERT INTO T SET a = 105
PROFILE INSERT INTO T SET a = 106
PROFILE UPDATE T SET a = 107 WHERE a = 2
SELECT (INSERT INTO T SET a = 3) AS r FROM T LIMIT 1
SELECT FROM T LET $y = (INSERT INTO T SET a = 4)
SELECT FROM T LET $y = (DELETE FROM T WHERE a = 1)
SELECT FROM T LET $y = (UPDATE T SET a = 7)
SELECT FROM T LET $y = (CREATE VERTEX T SET a = 17)
SELECT FROM T LET $y = (INSERT INTO T CONTENT {"a": 18})
SELECT FROM T LET $y = (UPDATE T SET a = 1 UPSERT WHERE a = 1)
SELECT FROM T LET $y = (TRUNCATE TYPE D9)
SELECT FROM T LET $y = (CREATE INDEX ON T (a) NOTUNIQUE)
SELECT FROM T LET $y = (ALTER TYPE T CUSTOM x = 2)
SELECT FROM T LET $y = (CREATE EDGE E FROM (SELECT FROM T WHERE a = 2) TO (SELECT FROM T WHERE a = 2))
SELECT FROM T LET $y = (DELETE VERTEX T WHERE a = 999)
SELECT FROM T LET $y = (REBUILD INDEX *)
SELECT FROM T LET $y = (CHECK DATABASE)
SELECT FROM T LET $a = 1, $y = (INSERT INTO T SET a = 21)
SELECT FROM T LET $y = (SELECT FROM (SELECT FROM (INSERT INTO T SET a = 19)))
SELECT FROM (INSERT INTO T SET a = 10)
SELECT FROM (CREATE VERTEX TYPE FromDdl)
SELECT FROM (UPDATE T SET a = 11 WHERE a = 100)
SELECT FROM (DELETE FROM T WHERE a = 98)
SELECT expand((INSERT INTO T SET a = 12))
SELECT FROM T WHERE (SELECT count(*) FROM (INSERT INTO T SET a = 13)) > 0
SELECT FROM T WHERE a IN (SELECT a FROM (INSERT INTO T SET a = 14))
SELECT FROM T WHERE NOT (a IN (SELECT a FROM (UPDATE T SET a = 15 RETURN AFTER)))
SELECT coalesce((INSERT INTO T SET a = 16), 1) FROM T
SELECT a, (UPDATE T SET a = 22 RETURN AFTER) FROM T
SELECT (SELECT FROM (INSERT INTO T SET a = 20)) FROM T
SELECT sum(a) FROM T WHERE a > (SELECT count(*) FROM (INSERT INTO T SET a = 23))
SELECT FROM T ORDER BY (SELECT count(*) FROM (INSERT INTO T SET a = 24))
SELECT FROM T GROUP BY a ORDER BY a LIMIT (SELECT count(*) FROM (INSERT INTO T SET a = 25))
SELECT count(*) FROM T WHERE a IN [1,2] AND (SELECT count(*) FROM (CREATE VERTEX T SET a = 26)) = 1
TRAVERSE out() FROM (INSERT INTO T SET a = 27)
TRAVERSE out() FROM T WHILE $depth < 2 AND (SELECT count(*) FROM (INSERT INTO T SET a = 28)) > 0
MATCH {type: T, as: t, where: ((SELECT count(*) FROM (INSERT INTO T SET a = 29)) > 0)} RETURN t
MATCH {type: T, as: t} RETURN t, (SELECT count(*) FROM (INSERT INTO T SET a = 30)) AS z
SELECT FROM T WHERE a = 1 UNION SELECT FROM (INSERT INTO T SET a = 31)
SELECT out('E') FROM T LET $y = (INSERT INTO T SET a = 32)
SELECT FROM T WHERE a = (SELECT a FROM (INSERT INTO T SET a = 33) LIMIT 1)
SELECT FROM T WHERE $parent.$current.a IN (SELECT a FROM (INSERT INTO T SET a = 34))
SELECT FROM T LET $y = (SELECT FROM (BEGIN))
SELECT FROM T LET $y = (SELECT FROM (UPDATE T SET a = a + 1 LIMIT 1))
SELECT FROM T LET $y = (MOVE VERTEX (SELECT FROM T WHERE a = 2) TO TYPE:V9)
SELECT FROM T LET $y = (CREATE DOCUMENT TYPE D10)
SELECT FROM T LET $y = (DROP TYPE E9)
SELECT FROM T LET $y = (ALIGN DATABASE)
SELECT FROM T LET $y = (INSERT INTO T SET a = 35 RETURN a)
SELECT FROM T LET $y = (INSERT INTO T FROM SELECT 36 AS a)
SELECT FROM T LET $y = (DELETE FROM T WHERE a = 100 LIMIT 1)
SELECT FROM T LET $y = (UPDATE T REMOVE s WHERE a = 2)
SELECT FROM T LET $y = (UPDATE T SET s = 'q' WHERE a = 2 RETURN BEFORE)
SELECT FROM T LET $y = (UPDATE T SET s = 'q' WHERE a = 2 RETURN COUNT)
SELECT FROM T LET $y = (CREATE VERTEX T CONTENT {"a": 37})
SELECT FROM T LET $y = (CREATE EDGE TYPE E11 IF NOT EXISTS)
SELECT FROM T LET $y = (CREATE VERTEX TYPE V12 IF NOT EXISTS)
SELECT FROM T LET $y = (DROP INDEX `T[a]`)
SELECT FROM T LET $y = (DELETE FROM T WHERE a = 2)
SELECT $y FROM T LET $y = (INSERT INTO T SET a = 38) LIMIT 1
SELECT FROM T WHERE a > 0 AND a < 1000 AND (a = 1 OR (SELECT count(*) FROM (INSERT INTO T SET a = 39)) = 1)
SELECT FROM T WHERE a IN (SELECT a FROM T WHERE a IN (SELECT a FROM (INSERT INTO T SET a = 40)))
SELECT FROM T UNWIND a
SELECT FROM T LET $y = (SELECT FROM T WHERE a = 1) FETCHPLAN *:0
SELECT FROM T LET $y = (SELECT expand(out('E')) FROM T)""".split('\n')
    cyp = """RETURN 1 AS x
MATCH (n:T) RETURN n.a AS a
CREATE (n:T {a: 200})
MATCH (n:T) SET n.a = 201
MATCH (n:T {a: 2}) DELETE n
MATCH (n:T {a: 2}) DETACH DELETE n
MERGE (n:T {a: 202})
MATCH (n:T) REMOVE n.s
UNWIND [1] AS x CREATE (:T {a: 203})
MATCH (n:T) WITH n SET n.a = 204 RETURN n
MATCH (n:T) FOREACH (x IN [1] | SET n.a = 205)
CALL { CREATE (:T {a: 206}) }
MATCH (n:T) CALL { WITH n SET n.a = 207 } RETURN n
MATCH (n:T) WITH n LIMIT 1 CREATE (n)-[:E]->(:T {a: 208})
RETURN [x IN [1,2] | x] AS l
MATCH (n:T) RETURN [(n)-->(m) | m.a] AS l
MATCH (n:T) WHERE EXISTS { MATCH (n)-->(m) } RETURN n.a
MATCH (n:T) WHERE EXISTS { CREATE (:T {a: 209}) } RETURN n.a
MATCH (n:T) RETURN COUNT { CREATE (:T {a: 210}) } AS c
MATCH (n:T) RETURN COLLECT { CREATE (:T {a: 211}) RETURN 1 } AS c
CREATE INDEX FOR (n:T) ON (n.a)
CALL db.labels()
CALL db.createLabel('LL')""".split('\n')
    ssc = ["INSERT INTO T SET a = 300; SELECT FROM T", "LET $x = (SELECT FROM T); RETURN $x", "RETURN 1", "LET $x = (INSERT INTO T SET a = 301); RETURN $x", "BEGIN; INSERT INTO T SET a = 302; COMMIT; SELECT FROM T",
           "SELECT FROM T LET $y = (INSERT INTO T SET a = 303)"]
    def fp(tag):
        return [op('c', 'SELECT count(*) AS n, sum(a) AS s FROM T', db, 'fp', id='fp-%s' % tag, ordered=True),
                op('c', 'SELECT name FROM schema:types ORDER BY name', db, 'fp', id='fpt-%s' % tag, ordered=True)]
    i = 0
    for s in sqls:
        i += 1; ops.append(op('q', s, db, 'ro-sql', id='ro-sql-%03d' % i)); ops += fp('sql%03d' % i)
    for lang in ('opencypher', 'cypher'):
        for s in cyp:
            i += 1; ops.append(op('q', s, db, 'ro-' + lang, id='ro-%s-%03d' % (lang, i), lang=lang)); ops += fp('%s%03d' % (lang, i))
    for s in ssc:
        i += 1; ops.append(op('q', s, db, 'ro-sqlscript', id='ro-ss-%03d' % i, lang='sqlscript')); ops += fp('ss%03d' % i)
    for s in sqls[:10] + sqls[24:34]:   # the GET form of the same door
        i += 1; ops.append(op('gq', s, db, 'ro-get', id='ro-get-%03d' % i)); ops += fp('get%03d' % i)
    for s in sqls[24:30]:   # the same statements through the write-capable door: must run on both
        i += 1; ops.append(op('c', s, db, 'cmd-sql', id='cmd-sql-%03d' % i)); ops += fp('cmd%03d' % i)
    for s in sqls[24:28]:   # serializers
        for ser in ('record', 'graph', 'studio'):
            i += 1; ops.append(op('q', s, db, 'ro-ser', id='ro-ser-%03d' % i, extra={'serializer': ser})); ops += fp('ser%03d' % i)
    ops.append(op('c', 'SELECT FROM T ORDER BY a', db, 'fp', id='final-T', ordered=True))
    ops.append(op('c', 'SELECT name, type FROM schema:types ORDER BY name', db, 'fp', id='final-types', ordered=True))
    return ops

RO2_RESET = [
    'DROP TYPE FromDdl IF EXISTS UNSAFE', 'DROP TYPE V9 IF EXISTS UNSAFE', 'DROP TYPE D9 IF EXISTS UNSAFE', 'DROP TYPE E9 IF EXISTS UNSAFE', 'DROP TYPE D10 IF EXISTS UNSAFE', 'DROP TYPE E11 IF EXISTS UNSAFE', 'DROP TYPE V12 IF EXISTS UNSAFE', 'DROP TYPE LL IF EXISTS UNSAFE',
    'TRUNCATE TYPE T UNSAFE', 'INSERT INTO T SET a = 1', 'INSERT INTO T SET a = 2, s = "x"', 'CREATE EDGE E FROM (SELECT FROM T WHERE a = 1) TO (SELECT FROM T WHERE a = 2)', 'CREATE DOCUMENT TYPE D9', 'CREATE EDGE TYPE E9']

def build_ro2():
    # the ro statements again, each one on a freshly reset database, so one hole cannot cascade into the next comparison; @rid masked
    base = build_ro(); db = 'ro'
    ops = [o for o in base if o['cat'] in ('pre', 'setup')]
    ops.append(op('c', 'CREATE DOCUMENT TYPE D9', db, 'setup')); ops.append(op('c', 'CREATE EDGE TYPE E9', db, 'setup'))
    for o in base:
        if o['cat'] in ('pre', 'setup', 'fp') or o['id'].startswith('final'): continue
        ops.append(op('c', ';\n'.join(RO2_RESET) + ';', db, 'reset', lang='sqlscript', id='reset-' + o['id'], ignore=1))
        o = dict(o); o['norid'] = True; ops.append(o)
        ops.append(op('c', 'SELECT count(*) AS n, sum(a) AS s FROM T', db, 'fp', id='fp2-' + o['id'], ordered=True))
        ops.append(op('c', "SELECT name FROM schema:types ORDER BY name", db, 'fp', id='fpt2-' + o['id'], ordered=True))
        ops.append(op('c', "SELECT count(*) AS n FROM schema:indexes", db, 'fp', id='fpi2-' + o['id'], ordered=True))
    return ops

RO3 = ['PROFILE UPDATE T SET a = 107 WHERE a = 2', 'PROFILE DELETE FROM T WHERE a = 2', 'PROFILE CREATE VERTEX T SET a = 108', 'PROFILE CREATE VERTEX TYPE PV', 'PROFILE DROP TYPE D9', 'EXPLAIN INSERT INTO T SET a = 109', 'EXPLAIN UPDATE T SET a = 109',
       'SELECT FROM (UPDATE T SET a = 11 WHERE a = 1)', 'SELECT FROM (UPDATE T SET a = 11 WHERE a = 1 RETURN AFTER)', 'SELECT FROM (DELETE FROM T WHERE a = 1)', 'SELECT FROM (DELETE FROM T WHERE a = 1 RETURN BEFORE)', 'SELECT FROM (TRUNCATE TYPE T UNSAFE)',
       'SELECT FROM (CREATE VERTEX T SET a = 110)', 'SELECT FROM (CREATE EDGE E FROM (SELECT FROM T WHERE a = 1) TO (SELECT FROM T WHERE a = 2))', 'SELECT FROM (DROP TYPE D9)', 'SELECT FROM (CREATE DOCUMENT TYPE D11)', 'SELECT FROM (ALTER TYPE T CUSTOM x = 1)',
       'SELECT FROM (CREATE INDEX ON T (a) NOTUNIQUE)', 'SELECT FROM (INSERT INTO T SET a = 111 RETURN a)', 'SELECT expand((UPDATE T SET a = 11 WHERE a = 1))', 'SELECT FROM T WHERE a IN (SELECT a FROM (UPDATE T SET a = 12 WHERE a = 2 RETURN AFTER a))',
       'SELECT (DELETE FROM T WHERE a = 2) AS r FROM T LIMIT 1', 'SELECT (UPDATE T SET a = 13 WHERE a = 2) AS r FROM T LIMIT 1', 'SELECT (CREATE VERTEX T SET a = 112) AS r FROM T LIMIT 1', 'SELECT (CREATE DOCUMENT TYPE D12) AS r FROM T LIMIT 1',
       'SELECT (DROP TYPE D9) AS r FROM T LIMIT 1', 'SELECT (TRUNCATE TYPE T UNSAFE) AS r FROM T LIMIT 1', 'SELECT (CREATE EDGE E FROM (SELECT FROM T WHERE a = 1) TO (SELECT FROM T WHERE a = 2)) AS r FROM T LIMIT 1',
       'SELECT (UPDATE T SET a = 14 UPSERT WHERE a = 77) AS r FROM T LIMIT 1', 'SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (DELETE FROM T WHERE a = 2)) >= 0', 'SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (UPDATE T SET a = 15 WHERE a = 2)) >= 0',
       'SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (DROP TYPE D9)) >= 0', 'SELECT FROM T WHERE a = 1 AND (SELECT count(*) FROM (CREATE DOCUMENT TYPE D13)) >= 0']

def build_ro3():
    db = 'ro'; ops = [o for o in build_ro() if o['cat'] in ('pre', 'setup')]
    ops.append(op('c', 'CREATE DOCUMENT TYPE D9', db, 'setup')); ops.append(op('c', 'CREATE EDGE TYPE E9', db, 'setup'))
    for k, st in enumerate(RO3):
        i = 'ro3-%03d' % k
        ops.append(op('c', ';\n'.join(RO2_RESET + ['DROP TYPE PV IF EXISTS UNSAFE', 'DROP TYPE D11 IF EXISTS UNSAFE', 'DROP TYPE D12 IF EXISTS UNSAFE', 'DROP TYPE D13 IF EXISTS UNSAFE', 'DELETE FROM E']) + ';\n' + 'CREATE EDGE E FROM (SELECT FROM T WHERE a = 1) TO (SELECT FROM T WHERE a = 2);', db, 'reset', lang='sqlscript', id='reset-' + i, ignore=1))
        ops.append(op('q', st, db, 'ro3', id=i, norid=True))
        for tag, sql in (('', 'SELECT count(*) AS n, sum(a) AS s FROM T'), ('t', 'SELECT name FROM schema:types ORDER BY name'), ('i', 'SELECT count(*) AS n FROM schema:indexes'), ('e', 'SELECT count(*) AS n FROM E')):
            ops.append(op('c', sql, db, 'fp', id='fp%s2-%s' % (tag, i), ordered=True))
    return ops

def build_misc():
    db = 'misc'
    ops = pre(db) + [op('c', s, db, 'setup') for s in ['CREATE VERTEX TYPE T', 'CREATE PROPERTY T.a INTEGER', 'CREATE PROPERTY T.s STRING', 'INSERT INTO T SET a = 1, s = "one"', 'INSERT INTO T SET a = 2, s = "two"', 'INSERT INTO T SET a = 3, s = "three"']]
    def q(cat, cmd, lang='sql', **kw): ops.append(op('q', cmd, db, cat, lang=lang, **kw))
    def c(cat, cmd, lang='sql', **kw): ops.append(op('c', cmd, db, cat, lang=lang, **kw))
    # 1. query engines registered by Class.forName
    for lang, cmd in [('sql', 'SELECT 1 AS x'), ('sqlscript', 'RETURN 1'), ('opencypher', 'RETURN 1 AS x'), ('cypher', 'RETURN 1 AS x'), ('gremlin', 'g.V().count()'), ('mongo', '{ collection: "T", query: { a: 1 } }'),
                      ('graphql', '{ __typename }'), ('graphql', '{ T { a } }'), ('redis', 'PING'), ('js', '1+1'), ('javascript', '1+1'), ('java', 'x'), ('python', '1+1'), ('nonexistent', 'x'), ('SQL', 'SELECT 2 AS x'), ('OpenCypher', 'RETURN 3 AS x')]:
        q('engine:' + lang, cmd, lang)
    # 2. script functions
    for lang in ('js', 'javascript', 'sql'):
        c('deffn', 'DEFINE FUNCTION misc.f_%s "return 7;" LANGUAGE %s' % (lang, lang) if lang != 'sql' else "DEFINE FUNCTION misc.f_sql 'SELECT 7 AS result' LANGUAGE sql")
        q('deffn', 'SELECT misc.f_%s() AS r' % lang)
    c('deffn', 'DEFINE FUNCTION misc.add "return a + b;" PARAMETERS [a,b] LANGUAGE js'); q('deffn', 'SELECT misc.add(2,3) AS r')
    c('deffn', 'DEFINE FUNCTION misc.py "return 1" LANGUAGE python'); q('deffn', 'SELECT misc.py() AS r')
    c('deffn', 'DELETE FUNCTION misc.add')
    # 3. full-text analyzers by class name (one type per analyzer), with stop words in several languages
    meta = json.load(open(HERE + '/meta-26102.json'))
    analyzers = sorted(e['type'] for e in meta['reflection'] if isinstance(e['type'], str) and e['type'].startswith('org.apache.lucene.analysis.') and e['type'].endswith('Analyzer'))
    analyzers += ['org.apache.lucene.analysis.standard.StandardAnalyzer', 'org.apache.lucene.analysis.ja.JapaneseAnalyzer', 'org.apache.lucene.analysis.ko.KoreanAnalyzer', 'org.apache.lucene.analysis.zh.SmartChineseAnalyzer', 'org.apache.lucene.analysis.nl.DutchAnalyzer', 'org.apache.lucene.analysis.NoSuchAnalyzer']
    text = 'The Quick brown foxes jumped over the lazy dogs running; der Hund und die Katze, le chat et la souris, el perro y la casa, 日本語のテキスト 한국어 텍스트 中文文本, Ünïcödé straße ÉCOLE'
    for n, a in enumerate(dict.fromkeys(analyzers)):
        t = 'Doc%d' % n; short = a.rsplit('.', 1)[1]
        c('ft:' + short, 'CREATE DOCUMENT TYPE %s' % t); c('ft:' + short, 'CREATE PROPERTY %s.text STRING' % t)
        c('ft:' + short, 'CREATE INDEX ON %s (text) FULL_TEXT METADATA {"analyzer": "%s"}' % (t, a))
        c('ft:' + short, 'INSERT INTO %s SET text = :t' % t, params={'t': text})
        for term in ('the', 'foxes', 'fox', 'dogs', 'dog', 'run*', 'der', 'und', 'le', 'et', 'la', 'el', 'y', '日本語', '日本', '한국어', '中文', 'ünïcödé', 'unicode', 'strasse', 'straße', 'ecole', 'école'):
            q('ft:' + short, "SELECT count(*) AS n FROM %s WHERE SEARCH_INDEX('%s[text]', :q) = true" % (t, t), params={'q': term})
    # 4. hash / convert / encoding / charsets
    for alg in ('MD5', 'SHA-1', 'SHA-224', 'SHA-256', 'SHA-384', 'SHA-512', 'SHA-512/256', 'SHA3-256', 'SHA3-512', 'MD2', 'XYZ', 'sha-256', 'BLAKE2B'):
        for v in ("'abc'", "'héllo 日本語 😀'", "''", "42"): q('hash', "SELECT %s.hash('%s') AS r" % (v, alg))
    for fmt in ('base64', 'hex', 'url', 'base64url', 'utf-8', 'xyz'):
        q('encode', "SELECT encode('héllo', '%s') AS r" % fmt); q('encode', "SELECT decode(encode('héllo', '%s'), '%s') AS r" % (fmt, fmt))
    for t in ('java.lang.Integer', 'java.lang.Long', 'java.lang.Double', 'java.lang.String', 'java.util.Date', 'java.math.BigDecimal', 'java.util.ArrayList', 'java.time.LocalDate', 'java.lang.Nope', 'integer', 'date', 'datetime'):
        for v in ("'42'", "42", "'2026-10-22'", "3.7", "[1]"): q('convert', "SELECT %s.convert('%s') AS r" % (v, t))
    for cs in ('UTF-8', 'UTF-16', 'ISO-8859-1', 'US-ASCII', 'Shift_JIS', 'EUC-KR', 'GBK', 'windows-1252', 'Big5', 'IBM037', 'x-nonexistent'):
        q('charset', "SELECT 'héllo日本'.asString() AS r, encode('héllo日本', 'base64') AS e")
        c('charset', 'ALTER DATABASE CHARSET %s' % cs); q('charset', "SELECT 'héllo日本' AS r, 'héllo日本'.length() AS l FROM T LIMIT 1")
    c('charset', 'ALTER DATABASE CHARSET UTF-8')
    # 5. dates, time zones, locales (CLDR data in the image)
    zones = ['UTC', 'GMT', 'Z', 'Asia/Seoul', 'America/New_York', 'America/Los_Angeles', 'Europe/Amsterdam', 'Europe/London', 'Asia/Kolkata', 'Asia/Kathmandu', 'Pacific/Chatham', 'Australia/Lord_Howe', 'Africa/Casablanca', 'America/St_Johns', 'EST', 'PST8PDT', 'CET', 'Etc/GMT+5', 'Asia/Tokyo', 'Pacific/Kiritimati', 'Nowhere/Land', '+09:00']
    pats = ['yyyy-MM-dd HH:mm:ss', "EEEE, MMMM d, yyyy 'at' hh:mm a zzz", 'EEE MMM dd HH:mm:ss zzzz yyyy', 'GGGG yyyy QQQ LLLL', 'yyyy-MM-dd\'T\'HH:mm:ssXXX', 'yyyyMMddHHmmssSSS Z VV O', 'EEEEE G a B', 'yyyy-DDD-ww-W-F-E', 'YYYY-ww-u', 'h:mm a']
    for z in zones:
        for p in pats[:6]:
            q('tz', "SELECT date('2026-03-29 01:30:00','yyyy-MM-dd HH:mm:ss','%s').format('%s') AS r" % (z, p))
        q('tz', "SELECT date('2026-10-22 13:45:10','yyyy-MM-dd HH:mm:ss','%s').asLong() AS r" % z)
        q('tz', "SELECT date('2026-10-25 01:30:00','yyyy-MM-dd HH:mm:ss','%s').asLong() AS r" % z)
    for p in pats:
        for d in ("date('2026-10-22 13:45:10','yyyy-MM-dd HH:mm:ss')", "date('1999-12-31 23:59:59','yyyy-MM-dd HH:mm:ss')", "date('2026-02-28','yyyy-MM-dd')"):
            q('datefmt', "SELECT %s.format(\"%s\") AS r" % (d, p))
    for loc in ('ko', 'ko_KR', 'de', 'de_DE', 'fr_FR', 'ja_JP', 'ar', 'th_TH_TH', 'zh_CN', 'tr', 'xx'):
        c('locale', 'ALTER DATABASE LOCALE.LANGUAGE %s' % loc.split('_')[0]);
        if '_' in loc: c('locale', 'ALTER DATABASE LOCALE.COUNTRY %s' % loc.split('_')[1])
        q('locale', "SELECT date('2026-10-22 13:45:10','yyyy-MM-dd HH:mm:ss').format('EEEE MMMM a') AS r, 'TITLE'.toLowerCase() AS l, 'i'.toUpperCase() AS u, format('%,.2f', 1234567.891) AS f")
    c('locale', 'ALTER DATABASE LOCALE.LANGUAGE en'); c('locale', 'ALTER DATABASE LOCALE.COUNTRY US')
    for z in ('Asia/Seoul', 'America/New_York', 'Nowhere/Land'):
        c('dbtz', "ALTER DATABASE TIMEZONE '%s'" % z)
        q('dbtz', "SELECT date('2026-10-22 13:45:10','yyyy-MM-dd HH:mm:ss').asLong() AS r, '2026-10-22 13:45:10'.asDatetime() AS d, date('2026-10-22 13:45:10','yyyy-MM-dd HH:mm:ss').format('yyyy-MM-dd HH:mm:ss zzz') AS f")
    c('dbtz', "ALTER DATABASE TIMEZONE 'UTC'")
    for f in ("format('%s %d %5.2f %x %o %e %10s %-5s| %b %c %,d', 'a', 5, 3.14159, 255, 8, 12345.678, 'r', 'l', true, 'c', 1234567)", "format('%08.3f %+d %(d % d', 3.14159, 5, -5, 5)", "format('%tY-%<tm-%<td', date('2026-10-22','yyyy-MM-dd'))", "format('%S %h %n', 'abc', 'abc')", "format('%s', null)", "format('%d', 'x')", "format('%1$s %1$s', 'twice')"):
        q('format', 'SELECT %s AS r' % f)
    # 6. bucket selection strategies by name / class name, then behaviour
    for strat in ('round-robin', 'thread', 'partitioned(a)', 'com.arcadedb.schema.RoundRobinBucketSelectionStrategy', 'com.arcadedb.schema.ThreadBucketSelectionStrategy', 'com.arcadedb.schema.PartitionedBucketSelectionStrategy', 'com.example.Missing'):
        t = 'B%d' % abs(hash(strat) % 10000)
        c('bucketstrat', 'CREATE DOCUMENT TYPE %s BUCKETS 3' % t); c('bucketstrat', 'ALTER TYPE %s BUCKETSELECTIONSTRATEGY `%s`' % (t, strat))
        c('bucketstrat', 'CREATE PROPERTY %s.a INTEGER' % t)
        for k in range(6): c('bucketstrat', 'INSERT INTO %s SET a = %d' % (t, k))
        q('bucketstrat', 'SELECT a, @rid.asString().substring(0, 3) AS bucket FROM %s ORDER BY a' % t, ordered=True)
        q('bucketstrat', "SELECT name, bucketSelectionStrategy FROM schema:types WHERE name = '%s'" % t)
    # 7. triggers
    for tr in ("CREATE TRIGGER tr1 AFTER CREATE ON TYPE T EXECUTE SQL \"UPDATE T SET s = s + '!' WHERE a = 1\"", "CREATE TRIGGER tr2 BEFORE CREATE ON TYPE T EXECUTE JAVASCRIPT 'return true;'", "CREATE TRIGGER tr3 BEFORE UPDATE ON TYPE T EXECUTE JAVA 'com.example.Missing'", "CREATE TRIGGER tr4 AFTER DELETE ON TYPE T EXECUTE JAVA 'java.lang.Object'"):
        c('trigger', tr); c('trigger', 'INSERT INTO T SET a = 50, s = "trg"'); q('trigger', 'SELECT a, s FROM T ORDER BY a', ordered=True)
    q('trigger', 'SELECT FROM schema:triggers')
    for n in ('tr1', 'tr2', 'tr3', 'tr4'): c('trigger', 'DROP TRIGGER ' + n)
    # 8. schema introspection
    for s in ('types', 'indexes', 'index', 'database', 'triggers', 'continuousAggregates', 'materializedViews', 'graphAnalyticalViews', 'stats', 'buckets', 'dictionary', 'zzz'):
        q('schema:' + s, 'SELECT FROM schema:' + s, mask=True)
    q('schema:User', 'SELECT FROM schema:User', mask=True)
    for s in ('SELECT name, type, properties FROM schema:types ORDER BY name', "SELECT FROM schema:types WHERE name = 'T'", 'SELECT count(*) AS n FROM schema:indexes', "SELECT FROM schema:database", 'SELECT FROM schema:types WHERE properties.size() > 0'):
        q('schema:q', s, mask=True)
    # 9. commands: DDL, maintenance, export/import/backup, explain/profile
    for s in ('EXPLAIN SELECT FROM T WHERE a = 1', 'EXPLAIN SELECT count(*) FROM T GROUP BY s', 'PROFILE SELECT FROM T WHERE a > 1', 'CHECK DATABASE', 'CHECK DATABASE FIX', 'ALIGN DATABASE', 'REBUILD INDEX *',
              'CREATE INDEX ON T (a) UNIQUE', 'CREATE INDEX ON T (s) FULL_TEXT', 'CREATE INDEX ON T (a, s) NOTUNIQUE', 'DROP INDEX `T[a]`', 'ALTER TYPE T CUSTOM k = 1', 'ALTER PROPERTY T.a MIN 0', 'ALTER PROPERTY T.a MAX 100',
              'ALTER DATABASE DATETIME_FORMAT "yyyy"', 'ALTER BUCKET T CUSTOM k = 1', 'CREATE BUCKET extra1', 'DROP BUCKET extra1', 'CREATE MATERIALIZED VIEW mv1 AS SELECT a FROM T', 'SELECT FROM schema:materializedViews', 'REFRESH MATERIALIZED VIEW mv1',
              'DROP MATERIALIZED VIEW mv1', 'EXPORT DATABASE file:///tmp/nsd-export.jsonl.tgz FORMAT jsonl OVERWRITE true', 'EXPORT DATABASE file:///tmp/nsd-export.graphml FORMAT graphml OVERWRITE true', 'EXPORT DATABASE file:///tmp/nsd-export-gson.json FORMAT graphson OVERWRITE true',
              'BACKUP DATABASE file:///tmp/nsd-backup.zip', 'IMPORT DATABASE file:///tmp/nsd-export.jsonl.tgz', 'IMPORT DATABASE file:///nonexistent.csv', 'SELECT sleep(1)', 'SELECT version()', 'SELECT FROM T WHERE a = 1 TIMEOUT 1000',
              'CREATE DOCUMENT TYPE Typ2 IF NOT EXISTS', 'DROP TYPE Typ2 IF EXISTS', 'CREATE PROPERTY T.m MAP', 'CREATE PROPERTY T.e EMBEDDED OF T', 'CREATE PROPERTY T.dd DATETIME_MICROS', 'CREATE PROPERTY T.dn DATETIME_NANOS', 'CREATE PROPERTY T.dc DECIMAL', 'CREATE PROPERTY T.ar ARRAY_OF_FLOATS',
              'INSERT INTO T SET dd = "2026-10-22 13:45:10.123456", dn = "2026-10-22 13:45:10.123456789", dc = 12345678901234567890.123456789, ar = [1.5, 2.5], m = {"k": 1}', 'SELECT dd, dn, dc, ar, m FROM T WHERE dc IS NOT NULL',
              'SELECT FROM T WHERE ar.size() = 2', 'SELECT dd.format("yyyy-MM-dd HH:mm:ss.SSSSSS") AS f, dn.asLong() AS l FROM T WHERE dd IS NOT NULL', 'TRUNCATE TYPE T UNSAFE', 'SELECT count(*) AS n FROM T'):
        c('cmd', s, mask=True)
    # 10. serializers, JSON edge cases
    for ser in ('record', 'graph', 'studio', 'nonexistent'):
        q('serializer', 'SELECT FROM schema:types', extra={'serializer': ser}, mask=True)
        q('serializer', 'SELECT 1 AS x, [1,2] AS l, {"k":"v"} AS m, date("2026-10-22","yyyy-MM-dd") AS d, 1.5e300 AS big, 12345678901234567890 AS huge', extra={'serializer': ser})
    for v in ('1.0E10', '1e-7', '123456789012345678', '0.1', '1.0E-5', '100.0', '9007199254740993', '-0.0', '1e400', '3.4028235E38', '1.17549435E-38', '4.9E-324', 'float(0.1)', 'double(0.1)', '0.1f', '1/3', 'decimal(1)/decimal(3)', '2147483648', '9223372036854775807', '-9223372036854775808', 'pow(2, 70)', 'sqrt(-1)', '1/0', '0.0/0.0'):
        q('numfmt', 'SELECT %s AS r' % v)
    return ops

def build_srv():
    ops = pre('srvdb')
    def g(p, cat='srv-get'): ops.append(op('g', db='', path=p, cat=cat, mask=True, whole=True))
    for p in ('/api/v1/ready', '/api/v1/server', '/api/v1/server?mode=basic', '/api/v1/server?mode=default', '/api/v1/server?mode=cluster', '/api/v1/databases', '/api/v1/exists/srvdb', '/api/v1/exists/nope', '/api/v1/server/events', '/api/v1/metrics', '/api/v1/server/groups', '/studio/index.html', '/api/v1/mcp', '/api/v1/openapi.json', '/nonexistent'): g(p)
    for cmd in ('list databases', 'get server events', 'get server settings', 'create database srvdb2', 'open database srvdb2', 'close database srvdb2', 'open database srvdb2', 'drop database srvdb2', 'drop database srvdb2', 'create database srvdb2', 'create database srvdb2',
                'set server setting arcadedb.server.name nsd', 'set server setting arcadedb.nonexistent 1', 'set database setting srvdb arcadedb.txWAL true', 'list users', 'create user {"name":"u1","password":"password1234","databases":{"srvdb":"admin"}}', 'get user u1', 'drop user u1', 'drop user u1',
                'align database srvdb', 'backup database srvdb', 'restore database srvdb2 file:///tmp/nope.zip', 'connect cluster x', 'ha status', 'shutdown nope', 'bogus command', ''):
        ops.append(op('s', cmd, cat='srv-cmd', mask=True, whole=True))
    for body in ({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 'x', 'version': '1'}}}, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, {'jsonrpc': '2.0', 'id': 3, 'method': 'resources/list'}, {'jsonrpc': '2.0', 'id': 4, 'method': 'nope'}):
        ops.append(op('p', path='/api/v1/mcp', body=body, cat='srv-mcp', mask=True, whole=True))
    for path, body in (('/api/v1/query/nope', {'language': 'sql', 'command': 'SELECT 1'}), ('/api/v1/command/srvdb', {'language': 'sql'}), ('/api/v1/command/srvdb', {'command': 'SELECT 1'}), ('/api/v1/command/srvdb', {'language': 'sql', 'command': 'SELECT 1', 'params': {'a': 1}, 'retries': 3}),
                       ('/api/v1/command/srvdb', {'language': 'sql', 'command': 'SELECT :a AS a', 'params': {'a': {'x': [1, 2]}}}), ('/api/v1/command/srvdb', {'language': 'sql', 'command': 'SELECT ? AS a', 'params': [5]}), ('/api/v1/query/srvdb', {'language': 'sql', 'command': 'SELEC 1'}),
                       ('/api/v1/query/srvdb', {'language': 'sql', 'command': 'SELECT FROM nope'}), ('/api/v1/begin/srvdb', None), ('/api/v1/commit/srvdb', None), ('/api/v1/rollback/srvdb', None), ('/api/v1/batch/srvdb', {'transaction': True, 'operations': []}), ('/api/v1/create/srvdb/T', {'a': 1})):
        ops.append(op('p', path=path, body=body, cat='srv-post', mask=True, whole=True))
    return ops

PROC_SHAPES = ['', "'N'", "'N','R'", '1', '[1,2]', '{}', "'N','R',{}", "{label:'N'}", "'x'", "'N', 'g'"]
def build_proc():
    ops = build_cy_graph_only()
    names = set()
    for p in glob.glob('$REPOS/humemai/arcadedb-embedded-python/engine/src/main/java/com/arcadedb/query/opencypher/procedures/**/*.java', recursive=True):
        s = open(p).read()
        for m in re.finditer(r'getName\(\)\s*\{\s*return\s+"([^"]+)"', s): names.add(m.group(1))
        for m in re.finditer(r'NAMESPACE\s*=\s*"([^"]+)"', s): pass
    names |= {'db.labels', 'db.relationshipTypes', 'db.propertyKeys', 'db.schema.visualization', 'dbms.procedures', 'dbms.functions', 'db.indexes', 'db.constraints', 'apoc.meta.stats', 'apoc.meta.schema'}
    for n in sorted(names):
        for s in PROC_SHAPES: ops.append(op('q', 'CALL %s(%s)' % (n, s), 'cy', 'proc:' + n, lang='opencypher'))
    return ops

def build_cy_graph_only():
    return [o for o in build_cy() if o['cat'] in ('setup', 'pre')]

def build_vec():
    import random
    db = 'vec'; rnd = random.Random(7); dim = 16
    ops = pre(db) + [op('c', s, db, 'setup') for s in ['CREATE VERTEX TYPE VV', 'CREATE PROPERTY VV.id LONG', 'CREATE PROPERTY VV.emb ARRAY_OF_FLOATS']]
    vecs = [[round(rnd.gauss(0, 1), 4) for _ in range(dim)] for _ in range(600)]
    ops += load_rows(db, 'VV', [{'id': i, 'emb': v} for i, v in enumerate(vecs)], per=100)
    for sim in ('COSINE', 'EUCLIDEAN', 'DOT_PRODUCT'):
        ops.append(op('c', 'CREATE INDEX ON VV (emb) LSM_VECTOR METADATA {"dimensions": %d, "similarity": "%s"}' % (dim, sim), db, 'setup'))
        for k in range(12):
            qv = [round(rnd.gauss(0, 1), 4) for _ in range(dim)]
            ops.append(op('q', "SELECT vectorNeighbors('VV[emb]', %s, 5) AS r" % json.dumps(qv), db, 'vec:' + sim, id='vec-%s-%02d' % (sim, k)))
            ops.append(op('q', "SELECT expand(vectorNeighbors('VV[emb]', %s, 5))" % json.dumps(qv), db, 'vec-expand:' + sim, id='vecx-%s-%02d' % (sim, k)))
        ops.append(op('c', 'DROP INDEX `VV[emb]`', db, 'setup', id='drop-%s' % sim))
    for f in ('vector.cosineSimilarity([1,2,3],[3,2,1])', 'vector.l2Distance([1,2,3],[3,2,1])', 'vector.normalize([3,4])', 'vector.dotProduct([1,2],[3,4])', 'vector.quantizeInt8([0.1,0.5,-0.3])', 'vector.quantizeBinary([0.1,-0.5,0.3,0.2,-1,1,2,3])'):
        ops.append(op('q', 'SELECT %s AS r' % f, db, 'vecfn'))
    return ops

def build_ts():
    db = 'ts'
    ops = pre(db) + [op('c', 'CREATE TIMESERIES TYPE Sensor TIMESTAMP ts TAGS (host STRING) FIELDS (temp DOUBLE, hum DOUBLE)', db, 'setup')]
    rows = []
    for i in range(400):
        rows.append("INSERT INTO Sensor SET ts = %d, host = 'h%d', temp = %s, hum = %s" % (1760000000000 + i * 60000, i % 3, round(20 + (i % 17) * 0.5, 1), round(50 + (i % 11) * 1.5, 1)))
    ops += script_ops(db, rows, per=100)
    for s in ("SELECT count(*) AS n FROM Sensor", "SELECT host, avg(temp) AS a, min(temp) AS mn, max(hum) AS mx, count(*) AS n FROM Sensor GROUP BY host ORDER BY host",
              "SELECT ts.timeBucket('1h', ts) AS t, avg(temp) AS a FROM Sensor GROUP BY t ORDER BY t", "SELECT ts.first(temp, ts) AS f, ts.last(temp, ts) AS l FROM Sensor", "SELECT ts.rate(temp, ts) AS r FROM Sensor",
              "SELECT ts.delta(temp, ts) AS d FROM Sensor", "SELECT ts.percentile(temp, 0.9) AS p FROM Sensor", "SELECT ts.movingAvg(temp, 3) AS m FROM Sensor", "SELECT FROM Sensor WHERE host = 'h1' AND ts BETWEEN 1760000600000 AND 1760003600000 ORDER BY ts",
              "SELECT FROM Sensor ORDER BY ts DESC LIMIT 5", "SELECT ts.interpolate(temp, 'linear') AS i FROM Sensor", "SELECT ts.correlate(temp, hum) AS c FROM Sensor", "SELECT ts.lag(temp, 1) AS l FROM Sensor LIMIT 3", "SELECT ts.rank() AS r FROM Sensor LIMIT 3",
              "SELECT promql('avg(temp)') AS p", "SELECT FROM schema:types WHERE name = 'Sensor'", "SELECT FROM schema:continuousAggregates"):
        ops.append(op('q', s, db, 'ts', mask=('schema:' in s)))
    return ops

BUILDERS = {'sqlT': lambda: build_sql('T'), 'sqlI': lambda: build_sql('I'), 'sqlB': lambda: build_sql('B'), 'cy': build_cy, 'fn': build_fn, 'mt': build_mt, 'ro': build_ro, 'ro2': build_ro2, 'ro3': build_ro3, 'misc': build_misc, 'srv': build_srv, 'proc': build_proc, 'vec': build_vec, 'ts': build_ts}

# ---------------------------------------------------------------------------------------------------- commands

def cmd_ops(name):
    os.makedirs(OUT, exist_ok=True)
    ops = BUILDERS[name]()
    with open('%s/%s%s.ops.jsonl' % (OUT, name, TAG), 'w') as f:
        for o in ops: f.write(json.dumps(o, ensure_ascii=False) + '\n')
    print(name, len(ops), 'ops')

def cmd_run(name, server, only=None, limit=None):
    ops = jl('%s/%s%s.ops.jsonl' % (OUT, name, TAG)); name = name + TAG
    if only: ids = set(l.strip() for l in open(only)); ops = [o for o in ops if o['id'] in ids]
    if limit: ops = ops[:limit]
    srv = Srv(server); res = []
    with open('%s/%s.%s%s.jsonl' % (OUT, name, server, '.rerun' if only else ''), 'w') as f:
        for n, o in enumerate(ops):
            st, js = do(srv, o)
            r = record(o, st, js); f.write(json.dumps(r, ensure_ascii=False) + '\n')
            if n % 2000 == 0: f.flush(); print(name, server, n, '/', len(ops), flush=True)

def classify(a, b):
    if a['canon'] == b['canon']: return 'agree'
    ea, eb = a['canon'].startswith('ERR:'), b['canon'].startswith('ERR:')
    if ea and eb: return 'err-class'
    if ea != eb: return 'err-vs-ok(native=%s)' % ('err' if ea else 'ok')
    return 'rows'

def cmd_compare(name):
    name = name + TAG
    ops = {o['id']: o for o in jl('%s/%s.ops.jsonl' % (OUT, name))}
    nat = {r['id']: r for r in jl('%s/%s.native.jsonl' % (OUT, name))}; jvm = {r['id']: r for r in jl('%s/%s.jvm.jsonl' % (OUT, name))}
    rn = {r['id']: r for r in jl('%s/%s.native.rerun.jsonl' % (OUT, name))} if os.path.exists('%s/%s.native.rerun.jsonl' % (OUT, name)) else {}
    rj = {r['id']: r for r in jl('%s/%s.jvm.rerun.jsonl' % (OUT, name))} if os.path.exists('%s/%s.jvm.rerun.jsonl' % (OUT, name)) else {}
    tot = agree = 0; detail_diff = 0; bycat = {}; diffs = []; nondet = 0
    for i, o in ops.items():
        if o['cat'] == 'pre' or i not in nat or i not in jvm: continue
        tot += 1; a, b = nat[i], jvm[i]; k = classify(a, b)
        if k == 'agree':
            agree += 1
            if a.get('detail') != b.get('detail'): detail_diff += 1
            continue
        if i in rn and i in rj:   # confirm pass: both servers self-consistent and still different?
            if rj[i]['canon'] != b['canon'] or rn[i]['canon'] != a['canon']: nondet += 1; bycat.setdefault('nondeterministic', 0); bycat['nondeterministic'] += 1; k = 'nondeterministic'
        c = o['cat'].split(':')[0]
        bycat.setdefault(c, [0, 0, 0]); bycat[c][0] += 1
        diffs.append({'id': i, 'cat': o['cat'], 'class': k, 'cmd': o.get('cmd', o.get('path')), 'lang': o.get('lang'), 'native': {x: a[x] for x in ('st', 'exc', 'detail', 'raw')}, 'jvm': {x: b[x] for x in ('st', 'exc', 'detail', 'raw')}})
    with open('%s/%s.diff.jsonl' % (OUT, name), 'w') as f:
        for d in diffs: f.write(json.dumps(d, ensure_ascii=False) + '\n')
    kinds = {}
    for d in diffs: kinds[d['class']] = kinds.get(d['class'], 0) + 1
    print(json.dumps({'set': name, 'statements': tot, 'agree': agree, 'differ': len(diffs), 'kinds': kinds, 'agree_but_error_text_differs': detail_diff, 'ids_with_diff_file': '%s.diff.jsonl' % name}))

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'ops': cmd_ops(a[1])
    elif a[0] == 'run':
        only = a[a.index('--only') + 1] if '--only' in a else None; lim = int(a[a.index('--limit') + 1]) if '--limit' in a else None
        cmd_run(a[1], a[2], only, lim)
    elif a[0] == 'compare': cmd_compare(a[1])
