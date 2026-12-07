#!/usr/bin/env python3
# REMOVE WHEN: see run.sh. matrix.py OUTDIR -> OUTDIR/matrix.txt: type x path for (1) the stored value of the declared property v against the embedded reference, (2) the same for the undeclared property u,
# (3) what HTTP (SQL, openCypher) and Bolt return for the reference record against the value written. same = identical; same* = numerically equal (BigDecimal scale, Integer/Long width); DIFF / ERR counts otherwise.
import json, sys, re, struct, collections
from decimal import Decimal
d = sys.argv[1]; cases = json.load(open("cases.json")); CS = {(c["t"], c["n"]): c for c in cases}
L = lambda f: [json.loads(l) for l in open(f"{d}/{f}")]
ref = {(r["type"], r["k"]): r["props"] for r in L("dump-ref.jsonl")}; wire = {(r["type"], r["k"], r["path"]): r["props"] for r in L("dump-wire.jsonl")}
ev = L("wire.jsonl"); TYPES = list(dict.fromkeys(c["t"] for c in cases)); PATHS = ["http_lit", "http_lit_num", "http_par", "http_par_alt", "bolt", "bolt_alt"]
NUM = {"Byte", "Short", "Integer", "Long", "Float", "Double", "BigDecimal"}
def benign(a, b):
    if not a or not b: return False
    (ca, va), (cb, vb) = a, b
    if ca in NUM and cb in NUM:
        try: return Decimal(va) == Decimal(vb)
        except Exception: return False
    if ca == cb == "ArrayList" and re.sub(r"Integer|Long", "N", va) == re.sub(r"Integer|Long", "N", vb): return True
    return False
cells = {"v": collections.defaultdict(lambda: [0, 0, 0, 0]), "u": collections.defaultdict(lambda: [0, 0, 0, 0])}   # ok, benign, diff, err
for e in ev:
    if e["op"] != "write" or e["k"].startswith("x_"): continue
    for prop in "vu":
        c = cells[prop][(e["type"], e["path"])]
        if e["err"]: c[3] += 1; continue
        r = ref.get((e["type"], e["k"]), {}).get(prop); w = wire.get((e["type"], e["k"], e["path"]), {}).get(prop)
        if r is None: c[3] += 1
        elif r == w: c[0] += 1
        elif benign(r, w): c[1] += 1
        else: c[2] += 1
def fmt(c):
    if c is None: return "-"
    ok, be, df, er = c
    s = ("same" if not be else "same*") if not df else f"DIFF {df}"
    return s + (f" ERR {er}" if er else "")
out = []
for prop, title in (("v", "stored value of the declared property v vs embedded reference"), ("u", "stored value of the undeclared property u vs embedded reference (JSON and SQL carry no Date/Decimal/Byte types, so inference differs by design)")):
    out += [f"## {title}", "| type | " + " | ".join(PATHS) + " |", "|---|" + "---|" * len(PATHS)]
    for t in TYPES: out.append(f"| {t} | " + " | ".join(fmt(cells[prop].get((t, p))) for p in PATHS) + " |")
    out.append("")
# reads
def f32(x): return struct.unpack("f", struct.pack("f", x))[0]
def py(t):
    k = t[0]
    if k == "null": return None
    if k == "list": return [py(x) for x in t[1]]
    if k == "map": return {a: py(b) for a, b in t[1].items() if not a.startswith("@")}
    if k in ("int",): return int(t[1])
    if k in ("jnum", "float"): return float(t[1])
    return t[1]
def ldt(s):
    m = re.match(r"(-?\d+)-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d)(?:\.(\d+))?)?)?", s)
    return tuple(int(x or 0) for x in m.groups()[:6]) + (int(((m[7] or "") + "0" * 9)[:9]),)
def judge(c, tg):
    t, s = c["t"], c.get("s"); k = tg[0]
    if t == "BOOLEAN": return "same" if tg == ["bool", s == "true"] else "DIFF"
    if t in ("BYTE", "SHORT", "INTEGER", "LONG"): return "same" if k == "int" and int(tg[1]) == int(s) else "DIFF"
    if t in ("FLOAT", "DOUBLE"):
        if s in ("NaN", "Infinity", "-Infinity"):
            return "rep" if (k == "str" and tg[1] in ("NaN", "PosInfinity", "NegInfinity")) else ("same" if k == "float" and tg[2] == "-" and str(float(s)) == str(float(tg[1])) else "DIFF")
        want = f32(float(s)) if t == "FLOAT" else float(s)
        got = float(tg[1]) if k in ("jnum", "float") else None
        if got is None: return "DIFF"
        if k == "jnum" and t == "FLOAT": got = f32(got)
        return "same" if got == want and (str(got) == str(want) or got != 0) else "DIFF"
    if t == "DECIMAL":
        if k in ("jnum", "int"): return "same" if Decimal(tg[1]) == Decimal(s) else "DIFF"
        return "rep (float)" if k == "float" and float(tg[1]) == float(Decimal(s)) else "DIFF"
    if t == "STRING": return "same" if k == "str" and tg[1] == s else "DIFF"
    if t == "BINARY":
        if k == "bytes": return "same" if tg[1] == s else "DIFF"
        return "rep (int list)" if k == "list" and bytes(x & 255 for x in py(tg)).hex() == s else "DIFF"
    if t == "DATE": return "same" if k in ("str", "Date") and tg[1] == s else "DIFF"
    if t in ("DATETIME", "DATETIME_SECOND", "DATETIME_MICROS", "DATETIME_NANOS"):
        keep = {"DATETIME": 3, "DATETIME_SECOND": 0, "DATETIME_MICROS": 6, "DATETIME_NANOS": 9}[t]; w = list(ldt(s)); w[6] = w[6] // 10 ** (9 - keep) * 10 ** (9 - keep)
        return "same" if k in ("str", "DateTime") and ldt(tg[1]) == tuple(w) else "DIFF"
    if t == "EMBEDDED": return "same" if k == "map" and py(tg) == {a: b for a, b in c["j"].items() if not a.startswith("@")} else "DIFF"
    return "same" if py(tg) == c["j"] and json.dumps(py(tg), sort_keys=True) == json.dumps(c["j"], sort_keys=True) else "DIFF"
PR = ["http", "http_proj", "http_cy", "bolt", "bolt_node", "http_record", "http_get", "http_studio", "http_graph"]
R = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
bad = []
for e in ev:
    if e["op"] == "read" and e["db"] == "ref" and e.get("k") is not None and not e["k"].startswith("x_") and (e["type"], e["k"]) in CS:
        j = judge(CS[(e["type"], e["k"])], e["v"]); R[e["type"]][e["proto"]][j] += 1
        if j == "DIFF": bad.append((e["proto"], e["type"], e["k"], e["v"]))
out += ["## value returned by each protocol for the embedded-written reference record (property v) vs the value written", "| type | " + " | ".join(PR) + " |", "|---|" + "---|" * len(PR)]
for t in TYPES:
    out.append(f"| {t} | " + " | ".join(", ".join(f"{k}{'' if k == 'same' else ' ' + str(n)}" if True else k for k, n in sorted(R[t][p].items())) or "-" for p in PR) + " |")
out += ["", "## DIFF reads"] + [f"{p} {t} {k} {json.dumps(v, ensure_ascii=False)[:120]}" for p, t, k, v in bad]
open(f"{d}/matrix.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
