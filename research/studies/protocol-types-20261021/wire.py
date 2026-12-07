#!/usr/bin/env python3
# REMOVE WHEN: see run.sh. wire.py CASES OUT: writes every case into database "wire" over HTTP (literal, JSON parameter, alternate parameter) and Bolt (neo4j driver types),
# then reads databases ref (written by the embedded API) and wire back over HTTP (record, projection, openCypher) and Bolt -> OUT (wire.jsonl, tagged values).
import base64, json, math, os, sys, urllib.request, urllib.error, datetime as dtm
from decimal import Decimal
import neo4j
from neo4j import GraphDatabase
import neo4j.time as nt

HTTP = os.environ.get("HTTP", "http://127.0.0.1:12483"); BOLT = os.environ.get("BOLT", "bolt://127.0.0.1:17691"); PW = os.environ.get("PW", "diffpass123")
cases = json.load(open(sys.argv[1])); out = open(sys.argv[2], "w")
def emit(**kw): out.write(json.dumps(kw, ensure_ascii=True) + "\n")

class Raw(str): pass
class FloatTxt(str): pass
def jdump(x):
    if isinstance(x, Raw): return str(x)
    if isinstance(x, bool): return "true" if x else "false"
    if x is None: return "null"
    if isinstance(x, float): return "NaN" if math.isnan(x) else ("Infinity" if x > 0 else "-Infinity") if math.isinf(x) else repr(x)
    if isinstance(x, (int,)): return str(x)
    if isinstance(x, str): return json.dumps(x, ensure_ascii=False)
    if isinstance(x, (list, tuple)): return "[" + ",".join(jdump(i) for i in x) + "]"
    if isinstance(x, dict): return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + jdump(v) for k, v in x.items()) + "}"
    raise TypeError(type(x))

import base64 as b64
def auth():
    return "Basic " + b64.b64encode(f"root:{PW}".encode()).decode()
def http(path, body):
    req = urllib.request.Request(HTTP + path, data=jdump(body).encode("utf-8"), headers={"Content-Type": "application/json", "Authorization": auth()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read().decode("utf-8"), parse_float=FloatTxt, parse_constant=FloatTxt), None
    except urllib.error.HTTPError as e: return None, f"HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}"
    except Exception as e: return None, f"{type(e).__name__} {e}"

TEMPORAL = ("DATETIME", "DATETIME_SECOND", "DATETIME_MICROS", "DATETIME_NANOS")
def parse_ldt(s):
    d, _, t = s.partition("T"); y, mo, da = map(int, d.split("-")); hh, mi, ss = t.split(":"); sec, _, frac = ss.partition(".")
    return y, mo, da, int(hh), int(mi), int(sec), int((frac + "000000000")[:9])
def epoch_ms(s):
    y, mo, da, hh, mi, sec, ns = parse_ldt(s)
    delta = dtm.datetime(y, mo, da, hh, mi, sec) - dtm.datetime(1970, 1, 1)
    return (delta.days * 86400 + delta.seconds) * 1000 + ns // 1_000_000
def val(c): return c["j"] if "j" in c else c.get("s")

def sql_lit(c):
    t = c["t"]; s = c.get("s")
    if t in ("BOOLEAN", "BYTE", "SHORT", "INTEGER", "LONG"): return s
    if t in ("FLOAT", "DOUBLE"): return None if s in ("NaN", "Infinity", "-Infinity") else s
    if t == "BINARY": return json.dumps(base64.b64encode(bytes.fromhex(s)).decode())
    if t in ("LIST", "MAP", "EMBEDDED"): return jdump(c["j"])
    return json.dumps(s, ensure_ascii=False)   # STRING, DECIMAL, DATE, DATETIME*
def sql_lit_num(c): return c["s"] if c["t"] == "DECIMAL" else None

def par_json(c, alt):
    t = c["t"]; s = c.get("s")
    if t in ("LIST", "MAP", "EMBEDDED"): return None if alt else c["j"]
    if alt:
        if t == "BINARY": return [b if b < 128 else b - 256 for b in bytes.fromhex(s)]
        if t == "DECIMAL": return s
        if t in TEMPORAL: return epoch_ms(s)
        return None
    if t in ("BOOLEAN",): return s == "true"
    if t in ("BYTE", "SHORT", "INTEGER", "LONG", "FLOAT", "DOUBLE", "DECIMAL"): return Raw(s)
    if t == "BINARY": return base64.b64encode(bytes.fromhex(s)).decode()
    return s

def bolt_val(c, alt):
    t = c["t"]; s = c.get("s")
    if t in ("LIST", "MAP", "EMBEDDED"): return None if alt else c["j"]
    if t == "BOOLEAN": return None if alt else s == "true"
    if t in ("BYTE", "SHORT", "INTEGER", "LONG"): return None if alt else int(s)
    if t in ("FLOAT", "DOUBLE"): return None if alt else float(s)
    if t == "DECIMAL": return float(s) if alt else s
    if t == "STRING": return None if alt else s
    if t == "BINARY": return None if alt else bytes.fromhex(s)
    if t == "DATE":
        if alt: return None
        y, m, d = map(int, s.split("-")); return nt.Date(y, m, d)
    y, mo, da, hh, mi, sec, ns = parse_ldt(s)
    return nt.DateTime.combine(nt.Date(y, mo, da), nt.Time(hh, mi, sec, ns, tzinfo=dtm.timezone.utc if alt else None))

def tag(x):
    if x is None: return ["null"]
    if isinstance(x, bool): return ["bool", x]
    if isinstance(x, int): return ["int", str(x)]
    if isinstance(x, FloatTxt): return ["jnum", str(x)]
    if isinstance(x, float): return ["float", repr(x), x.hex() if math.isfinite(x) else "-"]
    if isinstance(x, str): return ["str", x]
    if isinstance(x, (bytes, bytearray)): return ["bytes", bytes(x).hex()]
    if isinstance(x, nt.Duration): return ["Duration", str(x), repr(tuple(x))]
    if isinstance(x, (list, tuple)): return ["list", [tag(i) for i in x]]
    if isinstance(x, dict): return ["map", {k: tag(v) for k, v in x.items()}]
    return [type(x).__name__, str(x), str(getattr(x, "tzinfo", None))]

# ---- writes
drv = GraphDatabase.driver(BOLT, auth=("root", PW))
def sess(db): return drv.session(database=db)
errs = 0
def log_write(path, c, err):
    global errs
    if err: errs += 1
    emit(op="write", path=path, type=c["t"], k=c["n"], err=err)

for c in cases:
    T = "T_" + c["t"]; k = c["n"]
    lit = sql_lit(c)
    if lit is None: log_write("http_lit", c, "skipped: no literal")
    else:
        _, err = http("/api/v1/command/wire", {"language": "sql", "command": f"INSERT INTO {T} SET k = {json.dumps(k)}, path = 'http_lit', v = {lit}, u = {lit}"}); log_write("http_lit", c, err)
    lit = sql_lit_num(c)
    if lit is not None:
        _, err = http("/api/v1/command/wire", {"language": "sql", "command": f"INSERT INTO {T} SET k = {json.dumps(k)}, path = 'http_lit_num', v = {lit}, u = {lit}"}); log_write("http_lit_num", c, err)
    for alt, path in ((False, "http_par"), (True, "http_par_alt")):
        v = par_json(c, alt)
        if v is None and alt: continue
        _, err = http("/api/v1/command/wire", {"language": "sql", "command": f"INSERT INTO {T} SET k = :k, path = :path, v = :v, u = :v", "params": {"k": k, "path": path, "v": v}}); log_write(path, c, err)
    for alt, path in ((False, "bolt"), (True, "bolt_alt")):
        v = bolt_val(c, alt)
        if v is None and alt: continue
        try:
            with sess("wire") as s: s.run(f"CREATE (n:{T} {{k: $k, path: $path, v: $v, u: $v}})", k=k, path=path, v=v).consume()
            log_write(path, c, None)
        except Exception as e: log_write(path, c, f"{type(e).__name__} {str(e)[:300]}")


# ---- extra probes (k starts with x_): offsets and zones, native Python types, Bolt Time/LocalTime/Duration
import zoneinfo
def x_http(label, k, path, via, text):
    body = {"language": "sql", "command": f"INSERT INTO {label} SET k = {json.dumps(k)}, path = '{path}', v = {json.dumps(text)}, u = {json.dumps(text)}"} if via == "lit" else \
           {"language": "sql", "command": f"INSERT INTO {label} SET k = :k, path = :path, v = :v, u = :v", "params": {"k": k, "path": path, "v": text}}
    _, err = http("/api/v1/command/wire", body); emit(op="write", path=path, type=label[2:], k=k, err=err)
def x_bolt(label, k, path, val, setv):
    try:
        with sess("wire") as s: s.run(f"CREATE (n:{label} {{k: $k, path: $path, {'v: $u, ' if setv else ''}u: $u}})", k=k, path=path, u=val).consume()
        emit(op="write", path=path, type=label[2:], k=k, err=None)
    except Exception as e: emit(op="write", path=path, type=label[2:], k=k, err=f"{type(e).__name__} {str(e)[:300]}")
for n, text in (("x_plus2", "2020-01-02T03:04:05+02:00"), ("x_z", "2020-01-02T03:04:05Z"), ("x_ams", "2020-07-02T03:04:05+02:00[Europe/Amsterdam]")):
    for via in ("lit", "par"): x_http("T_DATETIME", n, "http_" + via, via, text)
tz2 = dtm.timezone(dtm.timedelta(hours=2)); ams = zoneinfo.ZoneInfo("Europe/Amsterdam")
x_bolt("T_DATETIME", "x_plus2", "bolt", dtm.datetime(2020, 1, 2, 3, 4, 5, 123456, tzinfo=tz2), True)
x_bolt("T_DATETIME", "x_ams", "bolt", dtm.datetime(2020, 7, 2, 3, 4, 5, tzinfo=ams), True)
x_bolt("T_DATETIME", "x_naive_native", "bolt", dtm.datetime(2020, 1, 2, 3, 4, 5, 123456), True)
x_bolt("T_DATE", "x_native_date", "bolt", dtm.date(2020, 1, 2), True)
x_bolt("T_STRING", "x_duration", "bolt", nt.Duration(months=1, days=2, seconds=3, nanoseconds=4), False)
x_bolt("T_STRING", "x_localtime", "bolt", nt.Time(3, 4, 5, 6), False)
x_bolt("T_STRING", "x_time", "bolt", nt.Time(3, 4, 5, 6, tzinfo=tz2), False)
x_bolt("T_STRING", "x_timedelta", "bolt", dtm.timedelta(days=1, seconds=2, microseconds=3), False)

# ---- reads
def rows_http(db, T, mode):
    if mode == "http": body = {"language": "sql", "command": f"SELECT FROM {T}"}
    elif mode == "http_proj": body = {"language": "sql", "command": f"SELECT k, path, v, u FROM {T}"}
    else: body = {"language": "opencypher", "command": f"MATCH (n:{T}) RETURN n.k AS k, n.path AS path, n.v AS v, n.u AS u"}
    r, err = http(f"/api/v1/query/{db}", body)
    if err: return None, err
    return r["result"], None
for db in ("ref", "wire"):
    for t in sorted({c["t"] for c in cases}):
        T = "T_" + t
        for mode in ("http", "http_proj", "http_cy"):
            rows, err = rows_http(db, T, mode)
            if err: emit(op="read", proto=mode, db=db, type=t, err=err); continue
            for r in rows: emit(op="read", proto=mode, db=db, type=t, k=r.get("k"), path=r.get("path"), v=tag(r.get("v")), u=tag(r.get("u")), hasv="v" in r, hasu="u" in r)
        try:
            with sess(db) as s:
                for r in s.run(f"MATCH (n:{T}) RETURN n.k AS k, n.path AS path, n.v AS v, n.u AS u"): emit(op="read", proto="bolt", db=db, type=t, k=r["k"], path=r["path"], v=tag(r["v"]), u=tag(r["u"]))
                for r in s.run(f"MATCH (n:{T}) RETURN n AS n"):
                    n = r["n"]; p = dict(n.items()); emit(op="read", proto="bolt_node", db=db, type=t, k=p.get("k"), path=p.get("path"), v=tag(p.get("v")), u=tag(p.get("u")), labels=sorted(n.labels))
        except Exception as e: emit(op="read", proto="bolt", db=db, type=t, err=f"{type(e).__name__} {str(e)[:300]}")

def find_rows(x, acc):
    if isinstance(x, dict):
        if "k" in x and "path" in x: acc.append(x)
        else:
            for v in x.values(): find_rows(v, acc)
    elif isinstance(x, list):
        for v in x: find_rows(v, acc)
    return acc
for ser in ("record", "studio", "graph"):
    for t in sorted({c["t"] for c in cases}):
        r, err = http("/api/v1/query/ref", {"language": "sql", "command": f"SELECT FROM T_{t}", "serializer": ser})
        if err: emit(op="read", proto="http_" + ser, db="ref", type=t, err=err); continue
        for row in find_rows(r.get("result"), []): emit(op="read", proto="http_" + ser, db="ref", type=t, k=row.get("k"), path=row.get("path"), v=tag(row.get("v")), u=tag(row.get("u")))
for t in sorted({c["t"] for c in cases}):   # GET query endpoint
    import urllib.parse
    q = urllib.parse.quote(f"SELECT FROM T_{t}", safe="")
    req = urllib.request.Request(f"{HTTP}/api/v1/query/ref/sql/{q}", headers={"Authorization": auth()})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"), parse_float=FloatTxt, parse_constant=FloatTxt)
        for row in find_rows(r.get("result"), []): emit(op="read", proto="http_get", db="ref", type=t, k=row.get("k"), path=row.get("path"), v=tag(row.get("v")), u=tag(row.get("u")))
    except Exception as e: emit(op="read", proto="http_get", db="ref", type=t, err=str(e)[:200])
emit(op="done", write_errors=errs, neo4j=neo4j.__version__)
out.close(); print("wire done, write errors:", errs)
