# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# compare.py OUTDIR QFILE : compares every route against the embedded Java route (emb-sql for SQL, emb-cy for Cypher).
import json, sys, glob, os, re, struct, datetime, collections
from decimal import Decimal
outdir, qfile = sys.argv[1:3]
Q = {q["id"]: q for q in json.load(open(qfile))}
D = collections.defaultdict(dict)   # phase -> route -> {id: result}
for f in glob.glob(f"{outdir}/*-*.json"):
    b = os.path.basename(f)[:-5]; ph, rt = b.split("-", 1)
    if ph in ("read", "write", "writeemb", "readback1", "readback2"): D[ph][rt] = json.load(open(f))
TS = re.compile(r"^(-?\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d))?(?:\.(\d+))?)?\s*(Z|[+-]\d\d(?::?\d\d)?)?$")
def tparse(s):
    m = TS.match(s)
    if not m: return None
    y, mo, d, h, mi, sec, frac, tz = m.groups()
    try: days = datetime.date(int(y), int(mo), int(d)).toordinal()
    except ValueError: return None
    ns = (((days * 24 + int(h or 0)) * 60 + int(mi or 0)) * 60 + int(sec or 0)) * 10**9 + int((frac or "").ljust(9, "0")[:9])
    if tz and tz != "Z":
        sg = -1 if tz[0] == "-" else 1; hh = int(tz[1:3]); mm = int(tz[-2:]) if len(tz) > 3 else 0
        ns -= sg * (hh * 60 + mm) * 60 * 10**9
    return ("time", ns)
def norm(c):
    t = c["t"]; v = c.get("v")
    if t in ("null", "missing"): return ("null",)
    if t in ("int", "jfloat", "float", "decimal"):
        try: return ("num", Decimal(v), t, c.get("j"))
        except Exception: return ("str", v)
    if t == "bool": return ("bool", v)
    if t in ("str", "date", "datetime", "rid"):
        tp = tparse(v) if isinstance(v, str) else None
        return tp or ("str", v)
    if t in ("bytes", "binary"): return ("bytes", v.lower())
    if t == "list": return ("list", [norm(x) for x in v])
    if t in ("map", "node", "rel"): return ("map", {k: norm(x) for k, x in v.items() if not k.startswith("@")})
    if t == "other" and isinstance(v, str) and tparse(v): return tparse(v)
    if t == "pgarray": return ("pgarray", v)
    return (t, v)
def f32(x):
    try: return struct.unpack("f", struct.pack("f", float(x)))[0]
    except Exception: return None
def show(n):
    k = n[0]
    if k == "num": return f"{n[2]}:{n[1]}"
    if k == "list": return "[" + ",".join(show(x) for x in n[1]) + "]"
    if k == "map": return "{" + ",".join(f"{a}:{show(b)}" for a, b in n[1].items()) + "}"
    return f"{k}:{n[1] if len(n) > 1 else ''}"[:160]
def pgarr(s):
    out, cur, q, i = [], "", False, 1
    if s == "{}": return []
    while i < len(s) - 1:
        ch = s[i]
        if q:
            if ch == "\\": i += 1; cur += s[i]
            elif ch == '"': q = False
            else: cur += ch
        elif ch == '"': q = True; cur = cur or ""; out.append(None) if False else None
        elif ch == ",": out.append(cur); cur = ""
        else: cur += ch
        i += 1
    out.append(cur); return out
def plain(n):
    k = n[0]
    if k == "num": return str(n[1]) if n[2] != "decimal" else format(n[1], "f")
    if k == "null": return "NULL"
    if k == "bool": return "true" if n[1] else "false"
    if k == "str": return n[1]
    if k == "list": return "[" + ",".join(plain(x) for x in n[1]) + "]"
    if k == "map": return json.dumps({a: plain(b) for a, b in n[1].items()})
    return str(n[1:])
def cmp(a, b, path):
    if a[0] == "list" and b[0] == "pgarray":
        got = pgarr(b[1]); want = [plain(x) for x in a[1]]
        return [] if got == want else [(path, "pgarray", show(a), b[1])]
    if a[0] == "bytes" and b[0] == "list":
        try:
            hx = bytes((int(x[1]) % 256) for x in b[1]).hex()
            return [(path, "jsonbytes", show(a), show(b))] if hx == a[1] else [(path, "kind", show(a), show(b))]
        except Exception: return [(path, "kind", show(a), show(b))]
    if a[0] == "num" and b[0] == "str" and (a[1].is_nan() or a[1].is_infinite()):
        ok = b[1] == {"NaN": "NaN", "Infinity": "PosInfinity", "-Infinity": "NegInfinity"}.get(str(a[1]))
        return [(path, "jsonnonfinite" if ok else "kind", show(a), show(b))]
    if a[0] != b[0]: return [(path, "null" if "null" in (a[0], b[0]) else "kind", show(a), show(b))]
    k = a[0]
    if k == "num":
        x, y = a[1], b[1]
        if x.is_nan() and y.is_nan(): return []
        if x.is_nan() or y.is_nan(): return [(path, "diff", show(a), show(b))]
        if x == y:
            if x.is_signed() != y.is_signed(): return [(path, "negzero", show(a), show(b))]
            if a[2] == "decimal" and b[2] == "decimal" and x.as_tuple().exponent != y.as_tuple().exponent: return [(path, "scale", show(a), show(b))]
            return []
        if a[2] == "decimal" and b[2] in ("float", "jfloat"): return [(path, "dec2double", show(a), show(b))]
        if a[3] == "Float" and f32(x) is not None and f32(x) == f32(y): return [(path, "f32", show(a), show(b))]
        try:
            if float(x) == float(y): return [(path, "f64", show(a), show(b))]
        except Exception: pass
        return [(path, "diff", show(a), show(b))]
    if k == "list":
        if len(a[1]) != len(b[1]): return [(path, "listlen", show(a), show(b))]
        return [d for i, (x, y) in enumerate(zip(a[1], b[1])) for d in cmp(x, y, f"{path}[{i}]")]
    if k == "map":
        out = []
        for key in sorted(set(a[1]) | set(b[1])):
            if key not in a[1] or key not in b[1]: out.append((f"{path}.{key}", "key", show(a[1].get(key, ("null",))) if key in a[1] else "ABSENT", show(b[1].get(key, ("null",))) if key in b[1] else "ABSENT"))
            else: out += cmp(a[1][key], b[1][key], f"{path}.{key}")
        return out
    return [] if a == b else [(path, "value", show(a), show(b))]
def desc(c):
    return c["t"] + (f":oid{c['oid']}" if "oid" in c else "") + (f"({c['j']})" if "j" in c else "") + (f"({c['py']})" if "py" in c else "")
diff, types, counts = [], [], collections.Counter()
for ph, routes in sorted(D.items()):
    qids = sorted({i for r in routes.values() for i in r})
    for qid in qids:
        lang = Q[qid]["lang"]; refname = "emb-sql" if lang == "sql" else "emb-cy"
        ref = routes.get(refname, {}).get(qid)
        if ref is None: continue
        for rt, res in sorted(routes.items()):
            r = res.get(qid)
            if r is None or rt == refname: continue
            if r["ok"] != ref["ok"]:
                if not r["ok"] and r["err"].startswith("SKIP"): continue
                diff.append((ph, qid, rt, "-", "errorstate", ("ok" if ref["ok"] else "ERR " + ref["err"])[:150], ("ok" if r["ok"] else "ERR " + r["err"])[:150])); counts[(rt, "errorstate")] += 1; continue
            if not r["ok"]: continue
            rc, cc = ref["cols"], r["cols"]
            if len(ref["rows"]) == 0 and len(r["rows"]) == 0: continue
            if len(ref["rows"]) != len(r["rows"]): diff.append((ph, qid, rt, "-", "rowcount", str(len(ref["rows"])), str(len(r["rows"])))); counts[(rt, "rowcount")] += 1; continue
            if sorted(rc) != sorted(cc): diff.append((ph, qid, rt, "-", "cols", str(rc), str(cc))); counts[(rt, "cols")] += 1; continue
            if len(ref["rows"]) != len(r["rows"]): diff.append((ph, qid, rt, "-", "rowcount", str(len(ref["rows"])), str(len(r["rows"])))); counts[(rt, "rowcount")] += 1; continue
            for i, (ra, rb) in enumerate(zip(ref["rows"], r["rows"])):
                da, db_ = dict(zip(rc, ra)), dict(zip(cc, rb))
                for c in rc:
                    for p, tier, x, y in cmp(norm(da[c]), norm(db_[c]), c):
                        if rt == "pg-ext-unk" and tier == "kind" and y.startswith("str:"): tier = "unktext"
                        diff.append((ph, qid, rt, f"row{i}", tier, x, y)); counts[(rt, tier)] += 1
        if qid.startswith(("S_col_", "C_col_", "S_echo_", "C_echo_", "S_agg", "C_agg", "S_lit", "C_lit", "S_arith", "C_arith")):
            for c in (ref["cols"] if ref["ok"] else []):
                if c == "id": continue
                line = [f"{qid}.{c}"]
                for rt, res in sorted(routes.items()):
                    r = res.get(qid)
                    if not r or not r["ok"] or c not in r["cols"]: continue
                    ci = r["cols"].index(c); line.append(rt + "=" + "/".join(sorted({desc(row[ci]) for row in r["rows"]})))
                types.append("  ".join(line))
grp = collections.OrderedDict()
for d in diff:
    k = (d[0], d[1], d[2], d[4], re.sub(r"\[\d+\]", "[]", d[3] if d[3] == "-" else "row"))
    g = grp.setdefault(k, [0, d]); g[0] += 1
with open(f"{outdir}/brief.txt", "w", errors="backslashreplace") as f:
    for k, (n, d) in grp.items(): f.write(f"{n}x | " + " | ".join(d) + "\n")
with open(f"{outdir}/diff.txt", "w", errors="backslashreplace") as f:
    for d in diff: f.write(" | ".join(d) + "\n")
with open(f"{outdir}/types.txt", "w", errors="backslashreplace") as f: f.write("\n".join(types) + "\n")
with open(f"{outdir}/counts.txt", "w") as f:
    for (rt, tier), n in sorted(counts.items()): f.write(f"{rt} {tier} {n}\n")
    f.write("phases/routes: " + json.dumps({p: sorted(r) for p, r in D.items()}) + "\n")
print(open(f"{outdir}/counts.txt").read())
