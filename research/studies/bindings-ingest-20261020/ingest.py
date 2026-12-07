# REMOVE WHEN: the bindings ingestion differential (2026-10-20) is read.
# uv run python ingest.py DIR NODES.jsonl OUT.json [declared]: the same rows (the cypher-diff synthetic nodes plus edge-case rows) written
# through eight ingestion paths of the Python bindings, each into its own type of one new database, then every stored property read back
# as its Java class and value (raw Java objects, no conversion). "declared" declares the synthetic properties' types first (as Arc.java does).
import json, sys
import arcadedb_embedded as a
DIR, NODES, OUT = sys.argv[1:4]; DECL = len(sys.argv) > 4 and sys.argv[4] == 'declared'
rows = [json.loads(l) for l in open(NODES)]
n0 = 10_000
EDGE = [{"big": v} for v in (2**31 - 1, 2**31, -2**31 - 1, 2**53 + 1, 2**63 - 1, -2**63, 0, -7)] + \
       [{"fl": v} for v in (-0.0, 1e-300, 1.5e308, 0.1, 3.0, 1e12, -2.5)] + \
       [{"st": v} for v in ("", "x" * 5000, "\U0001F600", "a\nb", "tab\tq\"uote\\")] + \
       [{"lst": v} for v in ([], [1, 2.5, "a", True, None], [[1, 2], [3]], [None], [2**40, 1], [1.0, 2.0])] + \
       [{"mp": {"k": 1, "n": {"m": [1, 2]}, "f": 0.5}}, {"mp": {}}, {"nul": None, "id2": 1}, {"bt": True}, {"bt": False}]
rows = rows + [dict(r, id=n0 + i) for i, r in enumerate(EDGE)]
# TEMPORAL=1 (2026-10-20): only rows of values JSON cannot carry (naive and aware datetimes, dates, Decimal, bytes), which take each
# path's non-JSON route (insert_many's per-row fallback, the bridge's tagged values)
import os, datetime as dt, decimal
if os.environ.get('TEMPORAL'):
    T = [{"dtn": dt.datetime(2026, 10, 20, 12, 34, 56, 789000)}, {"dtn": dt.datetime(1969, 12, 31, 23, 59, 59)},
         {"dtu": dt.datetime(2026, 10, 20, 12, 34, 56, tzinfo=dt.timezone.utc)}, {"dtk": dt.datetime(2026, 10, 20, 21, 34, 56, tzinfo=dt.timezone(dt.timedelta(hours=9)))},
         {"dtm": dt.datetime(2026, 10, 20, 12, 34, 56, 123456)}, {"d": dt.date(2026, 10, 20)}, {"d": dt.date(1900, 1, 1)},
         {"dec": decimal.Decimal("19.90")}, {"dec": decimal.Decimal("-0.000001")}, {"dec": decimal.Decimal("12345678901234567890.5")},
         {"by": b"\x00\x01\xff"}, {"lt": [dt.date(2026, 1, 1), decimal.Decimal("1.5")]}]
    rows = [dict(r, id=n0 + 100 + i) for i, r in enumerate(T)]
keys = sorted({k for r in rows for k in r})
db = a.create_database(DIR)
PATHS = {'doc_set': 'D', 'insert_many': 'D', 'insert_columns': 'D', 'sql_insert_content': 'D',
         'vertex_set': 'V', 'create_vertices': 'V', 'cypher_unwind_params': 'V', 'sql_create_vertex_content': 'V'}
for p, kind in PATHS.items():
    db.command('sql', f'CREATE {"DOCUMENT" if kind == "D" else "VERTEX"} TYPE {p}')
    if DECL:
        for k, t in (('id', 'LONG'), ('g', 'LONG'), ('i', 'LONG'), ('f', 'DOUBLE'), ('s', 'STRING'), ('b', 'BOOLEAN'), ('li', 'LIST'), ('ls', 'LIST')):
            db.command('sql', f'CREATE PROPERTY {p}.{k} {t}')
err = {}
def attempt(p, fn):
    try: fn()
    except Exception as e: err[p] = f'{type(e).__name__}: {str(e).splitlines()[0][:300]}'
def doc_set():
    with db.transaction():
        for r in rows:
            d = db.new_document('doc_set')
            for k, v in r.items(): d.set(k, v)
            d.save()
def vertex_set():
    with db.transaction():
        for r in rows:
            v = db.new_vertex('vertex_set')
            for k, x in r.items(): v.set(k, x)
            v.save()
def sql_content(stmt, t):
    with db.transaction():
        for r in rows: db.command('sql', f'{stmt} {t} CONTENT {json.dumps(r, default=str)}')
attempt('doc_set', doc_set)
attempt('insert_many', lambda: db.insert_many('insert_many', rows))
attempt('insert_columns', lambda: db.insert_columns('insert_columns', {k: [r.get(k) for r in rows] for k in keys}))
attempt('sql_insert_content', lambda: sql_content('INSERT INTO', 'sql_insert_content'))
attempt('vertex_set', vertex_set)
def cv():
    with db.graph_batch(parallel_flush=False) as b: b.create_vertices('create_vertices', rows)
attempt('create_vertices', cv)
def cy():
    # openCypher refuses a map as a property value (by design): the map rows stay out of this path
    with db.transaction(): db.command('opencypher', 'UNWIND $rows AS r CREATE (n:cypher_unwind_params) SET n = r', {'rows': [r for r in rows if 'mp' not in r]})
attempt('cypher_unwind_params', cy)
attempt('sql_create_vertex_content', lambda: sql_content('CREATE VERTEX', 'sql_create_vertex_content'))
def jdesc(v):
    """Java class and value of a stored property, lists and maps element by element."""
    if v is None: return None
    c = str(v.getClass().getSimpleName()) if hasattr(v, "getClass") else type(v).__name__
    if hasattr(v, 'getClass') and v.getClass().isArray(): return [c, [jdesc(x) for x in v]]
    if hasattr(v, 'entrySet'): return ['Map', {str(e.getKey()): jdesc(e.getValue()) for e in v.entrySet()}]
    if hasattr(v, 'iterator') and not isinstance(v, str) and c not in ('String',): return ['List', [jdesc(x) for x in v]]
    return [c, str(v)]
dump = {}
for p in PATHS:
    recs = {}
    if p not in err:
        for r in db.query('sql', f'SELECT FROM {p}'):
            jr = r._java_result if hasattr(r, '_java_result') else r
            el = jr.getElement().get() if jr.isElement() else None
            props = {str(k): jdesc(el.get(k)) for k in el.getPropertyNames()} if el is not None else {}
            recs[str(el.get('id'))] = props
    dump[p] = recs
engine = a.__version__
db.close()
json.dump({'engine': engine, 'declared': DECL, 'rows': len(rows), 'err': err, 'dump': dump}, open(OUT, 'w'), sort_keys=True)
print('RESULT', engine, 'declared' if DECL else 'schemaless', 'rows', len(rows), 'errors', err)
