# REMOVE WHEN: the bindings result-path differential (2026-10-20) is read.
# uv run python paths.py DB QUERIES BASE OUT: every query of QUERIES through six result paths of the Python bindings on DB (a copy of the
# cypher-diff database built by the bindings' engine): to_list, Result.to_dict, iter_dicts, to_json_list, to_columns and Java's own
# Result.toJSON(). Skips what BASE (the Java run's answers) marks TIMEOUT or TOOBIG, or ran over 2 s. Writes one line per query to OUT with
# the canonical rows of each path and which comparisons failed.
import json, math, sys, time
import arcadedb_embedded as a
from arcadedb_embedded.type_conversion import convert_java_to_python
DB, QF, BASE, OUT = sys.argv[1:5]
db = a.open_database(DB)
base = {r['id']: r for r in map(json.loads, open(BASE))}

def jname(o): return type(o).__name__ if type(o).__module__ in ('jpype', '_jpype') or type(o).__name__.startswith(('com.', 'java.')) else None
def native(v):
    """to_list's value in to_json_list's form: a record as its properties, a path as nodes/relationships/length, NaN and infinities None."""
    n = jname(v)
    if n and ('Vertex' in n or 'Edge' in n or 'Document' in n):
        return {str(k): native(convert_java_to_python(x)) for k, x in v.toMap(False).items()}
    if n and 'Path' in n:
        return {'_type': 'path', 'nodes': [native(x) for x in v.getVertices()], 'relationships': [native(x) for x in v.getEdges()], 'length': int(v.length())}
    if isinstance(v, float) and not math.isfinite(v): return None
    if isinstance(v, list): return [native(x) for x in v]
    if isinstance(v, dict): return {k: native(x) for k, x in v.items()}
    return v
def ident(v):
    """to_list's value with records as their RID, for comparing the three Python-object paths with each other."""
    n = jname(v)
    if n and ('Vertex' in n or 'Edge' in n or 'Document' in n): return '@' + str(v.getIdentity())
    if n and 'Path' in n: return '@path ' + str(v)
    if isinstance(v, float) and math.isnan(v): return 'NaN'
    if isinstance(v, list): return [ident(x) for x in v]
    if isinstance(v, dict): return {k: ident(x) for k, x in v.items()}
    if n: return f'<{n} {v}>'
    return v
def cols_rows(c):
    names = list(c); n = len(c[names[0]]) if names else 0
    out = []
    for i in range(n):
        row = {}
        for k in names:
            x = c[k][i]
            if hasattr(x, 'item'): x = x.item()
            row[k] = None if isinstance(x, float) and math.isnan(x) else x   # to_columns promotes a null to NaN in a number column
        out.append(row)
    return out
def nanless(rows): return [{k: (None if isinstance(x, float) and not math.isfinite(x) else x) for k, x in r.items()} for r in rows]
def J(x): return json.dumps(x, sort_keys=True, default=str)
def fl(v):  # to_columns promotes a nullable integer column to float64 (documented): numbers compared as floats there
    if isinstance(v, bool) or v is None: return v
    if isinstance(v, (int, float)): return float(v)
    if isinstance(v, list): return [fl(x) for x in v]
    if isinstance(v, dict): return {k: fl(x) for k, x in v.items()}
    return v
def run(fn):
    try: return ('ok', fn())
    except Exception as e: return ('err', type(e).__name__ + ': ' + str(e).split('\n')[0][:160])

with open(OUT, 'w') as out:
    for line in open(QF):
        q = json.loads(line); b = base.get(q['id'], {})
        if (not b.get('ok') and b.get('err') in ('TIMEOUT', 'TOOBIG')) or b.get('ms', 0) > 2000:
            out.write(json.dumps({'id': q['id'], 'skip': b.get('err') or 'slow'}) + '\n'); continue
        Q = lambda: db.query('opencypher', q['q'])
        P = {'to_list': run(lambda: Q().to_list()), 'to_dict': run(lambda: [r.to_dict() for r in Q()]), 'iter_dicts': run(lambda: list(Q().iter_dicts())),
             'json_list': run(lambda: Q().to_json_list()), 'columns': run(lambda: cols_rows(Q().to_columns())), 'java_json': run(lambda: [json.loads(r.to_json()) for r in Q()])}
        st = {k: v[0] for k, v in P.items()}; bad = []
        if len(set(st.values())) > 1: bad.append('outcome')
        if st['to_list'] == 'ok':
            L = P['to_list'][1]; Li = J([{k: ident(x) for k, x in r.items()} for r in L])
            for k in ('to_dict', 'iter_dicts'):
                if st[k] == 'ok' and J([{c: ident(x) for c, x in r.items()} for r in P[k][1]]) != Li: bad.append(k)
            Ln = [{k: native(x) for k, x in r.items()} for r in L]
            if st['json_list'] == 'ok' and J(P['json_list'][1]) != J(Ln): bad.append('json_list')
            if st['columns'] == 'ok' and L and J(fl(P['columns'][1])) != J(fl(nanless([{k: native(x) for k, x in r.items()} for r in L]))): bad.append('columns')
            if st['java_json'] == 'ok':   # Java's toJSON writes a record as its RID and NaN as null: compare only rows without records
                if not any('@' in J(r) for r in [{k: ident(x) for k, x in r.items()} for r in L]) and J(nanless(L)) != J([{k: x for k, x in r.items() if not k.startswith('@')} for r in P['java_json'][1]]): bad.append('java_json')
        out.write(json.dumps({'id': q['id'], 'bad': bad, 'st': st} | ({'paths': {k: (v[0], J(v[1])[:600]) for k, v in P.items()}} if bad else {}), default=str) + '\n')
db.close()
