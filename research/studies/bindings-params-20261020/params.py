# REMOVE WHEN: the bindings parameter round-trip check (2026-10-20) is read.
# uv run python params.py DB: every value of the ingestion differential's rows (ints at the 32/53/64-bit edges, floats, strings, lists,
# maps, datetimes, Decimal, bytes) bound as a named parameter and returned by `RETURN $p AS x` (openCypher) and `SELECT :p AS x` (SQL);
# prints each value whose returned value or Python type differs from the one bound (lists and maps compared element by element).
import sys, json, math, datetime as dt, decimal
import arcadedb_embedded as a
V = [0, -7, 2**31 - 1, 2**31, -2**31 - 1, 2**53 + 1, 2**63 - 1, -2**63, -0.0, 1e-300, 1.5e308, 0.1, 3.0, 1e12, -2.5, float('inf'), float('nan'),
     "", "x" * 5000, "\U0001F600", "a\nb", "tab\tq\"uote\\", "日本語", True, False, None, [], [1, 2.5, "a", True, None], [[1, 2], [3]], [None], [2**40, 1],
     [1.0, 2.0], {"k": 1, "n": {"m": [1, 2]}, "f": 0.5}, {}, dt.datetime(2026, 10, 20, 12, 34, 56, 789000), dt.datetime(1969, 12, 31, 23, 59, 59),
     dt.datetime(2026, 10, 20, 12, 34, 56, tzinfo=dt.timezone.utc), dt.datetime(2026, 10, 20, 21, 34, 56, tzinfo=dt.timezone(dt.timedelta(hours=9))),
     dt.datetime(2026, 10, 20, 12, 34, 56, 123456), dt.date(2026, 10, 20), dt.date(1900, 1, 1), decimal.Decimal("19.90"), decimal.Decimal("-0.000001"),
     decimal.Decimal("12345678901234567890.5"), b"\x00\x01\xff", [dt.date(2026, 1, 1), decimal.Decimal("1.5")]]
def key(v):
    if isinstance(v, float) and math.isnan(v): return ('float', 'nan')
    if isinstance(v, float) and v == 0: return ('float', str(v))   # keep -0.0 apart from 0.0
    if isinstance(v, list): return ('list', tuple(key(x) for x in v))
    if isinstance(v, dict): return ('dict', tuple(sorted((str(k), key(x)) for k, x in v.items())))
    return (type(v).__name__, repr(v))
db = a.create_database(sys.argv[1])
bad = 0
for lang, q in (('opencypher', 'RETURN $p AS x'), ('sql', 'SELECT :p AS x')):
    for v in V:
        for path in ('to_list', 'to_dict'):
            try:
                rs = db.query(lang, q, {'p': v})
                got = rs.to_list()[0]['x'] if path == 'to_list' else next(iter(rs)).to_dict()['x']
                ok = key(got) == key(v)
            except Exception as e:
                got, ok = f'ERR {type(e).__name__}: {str(e).splitlines()[0][:120]}', False
            if not ok:
                bad += 1; print(f'RESULT DIFF {lang:10} {path:7} bound {type(v).__name__}:{repr(v)[:60]} -> {type(got).__name__}:{repr(got)[:80]}')
print(f'RESULT engine={a.__version__} values={len(V)} checks={len(V) * 4} differing={bad}')
db.close()
