# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# summarize.py : writes out/summary.txt. Every number and value below comes from files in out/; the sentences between are fixed text.
import json, glob, os, re, collections
O = "out"; L = []
def w(s=""): L.append(s)
def load(p): return json.load(open(p))
w("PROTOCOL DIFF 2026-10-17: same query through embedded Java, HTTP command API, PostgreSQL wire and Bolt (draft, nothing filed)")
w("Jars: ~/build-scratch/jars-a759246daa/arcadedb-lib (main, 26.11.1-SNAPSHOT). Server: docker, cores 6-7, -m 4g, Bolt + Postgres plugins, ports on 127.0.0.1. One database loaded over HTTP (load.py).")
w("Routes: http-sql, http-cy ('cypher'), http-ocy ('opencypher'), pg-simple (simple protocol), pg-ext (typed OIDs, text format), pg-ext-bin (binary-format params), pg-ext-unk (OID 0), pg-ext-binres (text params, BINARY result format, decoded in client.py), bolt (neo4j 6.3.1), emb-sql, emb-cy (Emb.java on the same database directory, server stopped).")
w("Reference for every comparison: the embedded route of the same language. Phases: read, write (typed params per route), readback1 (server routes, then embedded), writeemb (embedded writes), readback2 (server restarted).")
w("")
w("== COVERAGE (queries answered ok/err per phase and route; from out/*/ files)")
for d in ("jdk25-run3", "jdk21-full"):
    tot = collections.OrderedDict()
    for f in sorted(glob.glob(f"{O}/{d}/*-*.json")):
        b = os.path.basename(f)[:-5]
        if b.startswith(("diff", "brief", "types", "counts")): continue
        ph, rt = b.split("-", 1); r = load(f)
        tot[(ph, rt)] = (sum(1 for v in r.values() if v["ok"]), sum(1 for v in r.values() if not v["ok"]))
    w(f"{d}: " + "; ".join(f"{ph}/{rt} {a}/{b}" for (ph, rt), (a, b) in tot.items()))
q = load("queries.json"); w(f"queries.json: {len(q)} statements; typed-parameter statements: {sum(1 for x in q if x['params'])}")
w("")
w("== CANDIDATE A: Cypher ORDER BY on a BINARY property returns a different row order on every execution (all Cypher routes; SQL is stable)")
w("Minimal case (C_min_binasc_N, 8 executions of the same statement per run; ids of the two rows in result order):")
w("  Cypher: MATCH (n:PV) WHERE n.id IN [1, 2] RETURN n.id AS id ORDER BY n.c_bin     SQL: SELECT id FROM Doc WHERE id IN [1, 2] ORDER BY c_bin")
w("  row 1 has c_bin = 0001feff, row 2 has c_bin = empty; the SQL order is stable ('21': empty first). Cypher flips between '21' and '12'.")
for d in ("min-jdk25-a", "min-jdk25-b", "min-jdk21-a"):
    w(f"  {d}:")
    for f in sorted(glob.glob(f"{O}/{d}/read-*.json")):
        rt = os.path.basename(f)[5:-5]; r = load(f)
        for kind in ("C_min_binasc", "S_min_binasc"):
            ks = sorted(k for k in r if k.startswith(kind + "_"))
            if ks:
                orders = ["".join(str(c[0]["v"]) for c in r[k]["rows"]) for k in ks]
                w(f"    {rt:9s} {kind[:1]} orders {' '.join(orders)}  distinct={len(set(orders))}")
w("  Source (working tree 9d65902, jars are a759246daa which is not in this repo's git): engine/src/main/java/com/arcadedb/query/opencypher/executor/steps/OrderByStep.java compareValues: byte[] is not Comparable and not handled, so the last line `return v1.toString().compareTo(v2.toString())` compares '[B@<identity hash>'.")
w("")
def mins(d, ids):
    out = []
    for f in sorted(glob.glob(f"{O}/{d}/read-*.json")):
        rt = os.path.basename(f)[5:-5]; r = load(f)
        for i in ids:
            x = r.get(i)
            if not x: continue
            def cell(c):
                v = c.get("v"); return "NULL" if c["t"] in ("null", "missing") else f"{c['t']}{'/' + str(c['oid']) if 'oid' in c else ''}{'(' + c['j'] + ')' if 'j' in c else ''}{'(' + c['py'] + ')' if 'py' in c else ''}:{json.dumps(v) if isinstance(v, (list, dict)) else v}"
            out.append(f"    {i} {rt}: " + ("ERR " + x["err"][:110] if not x["ok"] else "[" + "; ".join(", ".join(cell(c) for c in row) for row in x["rows"]) + "]"))
    return out
def same(ids):
    a, b, c = (mins(d, ids) for d in ("min-jdk25-a", "min-jdk25-b", "min-jdk21-a"))
    return f"stable: JDK25 run a == run b: {a == b}; JDK25 == JDK21: {a == c}"
w("== CANDIDATE B: offset-bearing DATETIME: the offset is dropped on store, and a predicate with the same offset-bearing value matches differently per route")
w("Minimal case: row 10 was loaded over HTTP as c_dtm = '2026-10-17T12:34:56.123+05:30'; the instant is 07:04:56.123Z. It is stored as wall clock 12:34:56.123 (same as row 1, which was loaded with 'Z'). Then")
w("  SELECT id FROM Doc WHERE c_dtm = <2026-10-17T12:34:56.123+05:30>   (Cypher: MATCH (n:PV) WHERE n.c_dtm = $p1 RETURN n.id)")
ids = ["S_min_tz_stored", "S_min_tz_eq_plus0530", "S_min_tz_eq_utc0704", "C_min_tz_stored", "C_min_tz_eq_plus0530", "C_min_tz_eq_utc0704"]
L.extend(mins("min-jdk25-a", ids)); w("  " + same(ids))
w("  Reading: an ISO string (HTTP JSON, PG untyped text) has its offset dropped and matches rows 1 and 10; an offset object (Bolt aware datetime, embedded OffsetDateTime) is compared as an instant and matches none; PG typed timestamptz (OID 1184) is refused. The instant 07:04:56.123Z is found by no route.")
w("  Source comment, engine/src/main/java/com/arcadedb/utility/DateUtils.java parseDateTimeKeepingWallClock (working tree 9d65902): 'The two callers of this chain disagree about that ... The bulk path rebases ... Type.convert strips ... (issue #4125) ... Reconciling the two ... is its own issue; issue #8090 ...'. So this split is known in a code comment; user docs not checked.")
w("")
w("== CANDIDATE C: PG untyped (OID 0) text parameter against a BINARY column matches nothing / cannot be converted; typed bytea (text or binary format) works")
ids = ["S_min_bytea_eq", "S_min_bytea_echo"]
L.extend(mins("min-jdk25-a", ids)); w("  " + same(ids))
for rt in ("pg-ext-unk",):
    r = load(f"{O}/jdk25-run3/write-{rt}.json"); w("  write with all parameters untyped: " + "; ".join(f"{k}: {v['err'][:120] if not v['ok'] else 'ok'}" for k, v in r.items()))
w("  Expected: a PostgreSQL server resolves an unknown-typed parameter from the column it is compared with or assigned to; here the string is never turned into bytes. Low severity: most drivers send bytea with OID 17.")
w("")
_r = load(f"{O}/jdk25-run4/read-emb-sql.json")["S_col_c_list"]; NESTED_J = _r["rows"][0][_r["cols"].index("c_list")]["v"][4].get("j")
_p = load(f"{O}/min-jdk25-a/read-pg-ext.json")["S_min_decimal"]["rows"][1][1]["v"]
w("== DOCUMENTED / PROTOCOL-LIMIT DIFFERENCES (not candidates)")
w(f"  PG numeric text of DECIMAL 1E-400 (row 13): length {len(_p)}, last characters '{_p[-6:]}', fractional digits {len(_p.split('.')[1])} (not cut; equal in value to the embedded BigDecimal in the comparer).")
ids = ["S_min_nonfinite", "C_min_nonfinite", "S_min_decimal", "C_min_decimal"]
L.extend(mins("min-jdk25-a", ids)); w("  " + same(ids))
for t in (
 "HTTP JSON: NaN and the two infinities come back as the STRINGS 'NaN', 'PosInfinity', 'NegInfinity' (JSON has no non-finite numbers); BINARY comes back as a list of signed ints; DATE/DATETIME as strings; DECIMAL as a JSON number with all digits (a double-based JSON parser loses them).",
 "HTTP Cypher 'RETURN n' / 'RETURN r' returns the record's fields as the row (@rid, @type, @cat, properties), with no column 'n' / 'r'; HTTP SQL 'SELECT *' and PG 'SELECT *' carry @rid and @type columns, the embedded Result does not list them.",
 "PG wire: DATETIME_MICROS/NANOS are timestamp (OID 1114) at microsecond resolution (sub-microsecond digits truncated, not rounded; a 9-digit text parameter is stored in full, the read-back is cut); DECIMAL is numeric without exponent; BYTE is int2; LIST is text[] with every element stringified (nested list as '[1,2]', map as JSON text, NULL kept); MAP/EMBEDDED are json (OID 114); LINK is varchar; a column whose values mix types (c_list[0] over rows holding int and string) is varchar so the int arrives as the string '1'; timestamptz parameters (OID 1184) are refused: 'Type with code 1184 not supported for deserializing'; list and map parameters have no PG type here (skipped).",
 "Bolt: no DECIMAL type, so DECIMAL arrives as float64 (28 digits cut; 1E-400 arrives as 0.0; see S/C_min_decimal above); no float32, FLOAT is widened to double; the Python driver refuses Decimal parameters client-side ('Values of type decimal.Decimal are not supported'); Cypher CREATE refuses a map as a property value on every Cypher route (also embedded); DATE/DATETIME arrive as neo4j.time.Date / local DateTime without a zone.",
 "Embedded Java API: SQL returns LocalDate/LocalDateTime, Cypher returns CypherDate/CypherLocalDateTime; a nested list inside a LIST property (c_list row 1, element 4) is a Java class '" + NESTED_J + "' in the embedded result, a list over HTTP and a quoted string inside the PG text[].",
 "Strings: a lone UTF-16 surrogate is refused on write (ValidationException, load.txt); c_str.substring(0,3) of 'x' + emoji splits the pair, the Java API returns the lone surrogate and HTTP/PG send '?'; a NUL character and a 70,000-character string round-trip on all routes (no diff in S_col_c_str).",
 "pg-ext-unk (OID 0) returns text for 'SELECT $1': values arrive as varchar strings (tier unktext)."):
    w("  - " + t)
w("")
w("== DIFF COUNTS BY ROUTE AND TIER (out/jdk25-run3/counts.txt, all phases; tiers: jsonbytes, jsonnonfinite, dec2double, f32, f64, scale, value (PG micros), pgarray, unktext, kind, cols, rowcount, errorstate, diff)")
w(open(f"{O}/jdk25-run3/counts.txt").read().split("phases/routes")[0].strip().replace("\n", "; "))
w("Residual 'f64' in bolt = 4.9E-324 printed as 5e-324 (same double, different shortest repr). Residual 'diff' = the random BINARY order of candidate A (and, run 3, http-ocy/bolt vs the equally random embedded order).")
def strip(p): return {re.sub(r"^\d+x \| ", "", l.strip()) for l in open(p) if "C_ord_c_bin" not in l}
a, b = strip(f"{O}/jdk25-run3/brief.txt"), strip(f"{O}/jdk21-full/brief.txt")
w(f"JDK 25 vs JDK 21 full matrix (brief.txt, ignoring the random BINARY order): only in JDK25: {len(a - b)}; only in JDK21: {len(b - a)}")
for x in sorted(a - b)[:5] + sorted(b - a)[:5]: w("   " + x[:200])
w("")
w("== PG BINARY RESULT FORMAT (pg-ext-binres, out/jdk25-run4): int2/4/8, float4/8, bool, bytea, text, date, timestamp, numeric, json, 1-D arrays decoded from the binary wire format")
w("  tiers for pg-ext-binres: " + "; ".join(l.strip() for l in open(f"{O}/jdk25-run4/counts.txt") if l.startswith("pg-ext-binres ")))
w("  tiers for pg-ext (text, same run): " + "; ".join(l.strip() for l in open(f"{O}/jdk25-run4/counts.txt") if l.startswith("pg-ext ")))
w("  Reading: binary and text results agree value for value (f32 = FLOAT widened to double by the Python decode; the 'kind' lines are json/array columns that the comparer does not decode in binary form: EMBEDDED json carries '@cat' and '@type' keys, an int8[] column arrives as the binary array of the first rows' type).")
w("")
w("== NO DIFFERENCE FOUND (compared against the embedded route; see diff.txt for everything that differed)")
w("sum/avg/min/max of DECIMAL, avg of INTEGER/LONG/SHORT/BYTE/FLOAT, GROUP BY, ORDER BY on every column type except BINARY in Cypher, NULL vs empty string, BYTE/SHORT/INTEGER/LONG limits, 2^53+1, NaN/Infinity/-0.0 (PG, Bolt, embedded), DECIMAL scale (1.500, 100, 1E+3 equal in value on all routes; PG prints plain digits), BINARY via PG/Bolt, rows written through one route and read through the others (readback1, readback2).")
open(f"{O}/summary.txt", "w", errors="backslashreplace").write("\n".join(L) + "\n")
print(len(L), "lines")
