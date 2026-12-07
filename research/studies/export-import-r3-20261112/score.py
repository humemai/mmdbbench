"""score.py OUT [OUT...]: the rules of README.md section 3 over the output folders of r3.py / run_all.sh (stdlib only; r3.py is loaded by path for the
declared schema, which needs no engine). One line per finding: `KIND RULE CELL TEXT`; the last line is the VERDICT. Exit 0 for PASS or FAIL (the
check worked and says what it found), 1 for INVALID or INCOMPLETE (the check itself is not trustworthy or did not finish).

Usage: python -I score.py OUT_NATIVE OUT_JVM [--cells N]      (--cells: how many cells a wheel must have, default 6)
"""
import importlib.util
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("r3_decl", os.path.join(HERE, "r3.py"))
r3 = importlib.util.module_from_spec(_spec)
sys.modules["r3_decl"] = r3
_spec.loader.exec_module(r3)  # loads the generator module of the eix study too (stdlib only); no engine is touched

WHEEL_VERSION = "26.11.1.post2"
PHASES = ["gen", "schema:src", "export", "import", "schema:imp", "mutate:idx", "schema:src_idx", "mutate:type", "schema:src_type"]
LINES = []
SEV = {"INVALID": 3, "INCOMPLETE": 2, "FAIL": 1, "PASS": 0, "INFO": -1}


def say(kind, rule, cell, text):
    LINES.append((kind, rule, cell, text))
    print("%s %s %s %s" % (kind, rule, cell, text))


def load_json(p):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def diff_desc(a, b):
    """The atomic differences between two schema descriptions (nested/flat shape): a type, a property (missing, added, declared type changed), an index
    definition (missing, added, an attribute changed). One difference per item, so a changed declared type counts once."""
    out = []
    for t in sorted(set(a) | set(b)):
        if t not in b:
            out.append("type %s missing" % t)
            continue
        if t not in a:
            out.append("type %s added" % t)
            continue
        if a[t]["kind"] != b[t]["kind"]:
            out.append("type %s kind %s vs %s" % (t, a[t]["kind"], b[t]["kind"]))
        pa, pb = {n: ty for n, ty in a[t]["props"]}, {n: ty for n, ty in b[t]["props"]}
        for n in sorted(set(pa) | set(pb)):
            if n not in pb:
                out.append("property %s.%s missing (declared %s)" % (t, n, pa[n]))
            elif n not in pa:
                out.append("property %s.%s added (declared %s)" % (t, n, pb[n]))
            elif pa[n] != pb[n]:
                out.append("property %s.%s declared type %s vs %s" % (t, n, pa[n], pb[n]))
        ia, ib = {json.dumps(ix[0]): ix for ix in a[t]["indexes"]}, {json.dumps(ix[0]): ix for ix in b[t]["indexes"]}
        for k in sorted(set(ia) | set(ib)):
            if k not in ib:
                out.append("index %s%s missing (%s)" % (t, k, json.dumps(ia[k][1:])))
            elif k not in ia:
                out.append("index %s%s added (%s)" % (t, k, json.dumps(ib[k][1:])))
            elif ia[k] != ib[k]:
                out.append("index %s%s changed %s vs %s" % (t, k, json.dumps(ia[k][1:]), json.dumps(ib[k][1:])))
    return out


def diff_idxlist(a, b):
    return ["index definition %s missing" % x for x in sorted(set(a) - set(b))] + ["index definition %s added" % x for x in sorted(set(b) - set(a))]


def readers_diff(name, a, b):
    if isinstance(a, dict) and "__error__" in a or isinstance(b, dict) and "__error__" in b:
        return None
    return diff_idxlist(a, b) if name == "idxlist" else diff_desc(a, b)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    want_cells = 6
    if "--cells" in sys.argv:
        want_cells = int(sys.argv[sys.argv.index("--cells") + 1])
        args = [a for a in args if a != str(want_cells)]
    rows = []
    for o in args:
        p = os.path.join(o, "rows.jsonl")
        if not os.path.exists(p):
            say("INCOMPLETE", "R14", o, "no rows.jsonl")
            continue
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                r["_out"] = o
                rows.append(r)
    cells = defaultdict(dict)
    for r in rows:
        key = (r["wheel"], r["size"], r["shape"], r["variant"])
        ph = r["phase"] + (":" + r["which"] if r["phase"] == "schema" else (":" + r["kind"] if r["phase"] == "mutate" else ""))
        cells[key][ph] = r
    per_wheel = defaultdict(int)
    idents = defaultdict(set)
    n_pass = n_cmp = 0
    for key in sorted(cells):
        wheel, size, shape, variant = key
        cl = "%s/%d/%s/%s" % key
        ph = cells[key]
        per_wheel[(wheel, size)] += 1
        for r in ph.values():
            idents[wheel].add((r.get("wheel_version"), r.get("engine_version"), r.get("backend_ok")))
        for k in PHASES:
            if k not in ph:
                say("INCOMPLETE", "R14", cl, "no row for phase %s" % k)
        for k, r in sorted(ph.items()):
            if not r.get("ok"):
                result = k in ("export", "import")  # an export or an import that raises is a result (R4); any other failed phase is the harness
                say("FAIL" if result else "INVALID", "R3" if result else "R14", cl, "phase %s failed (%s): %s" % (k, r.get("where"), str(r.get("error"))[:300]))
        o = ph.get("gen", {}).get("_out") or next(iter(ph.values()))["_out"]
        tag = "%s-%d-%s-%s" % key
        dg = {w: load_json(os.path.join(o, "digests", "%s-%s.json" % (tag, w))) for w in ("src", "imp", "src_idx", "src_type")}
        decl = json.loads(json.dumps(r3.declared_desc(shape)))
        dc = r3.counts_of(decl)
        src = dg["src"]
        if src is None:
            say("INCOMPLETE", "R3", cl, "no schema digest of the source database")
            continue
        # R3a: the reader must see the schema that was declared (a vacuous reader is INVALID, never a pass)
        good = [n for n in ("nested", "flat") if src["schema"].get(n) == decl]
        got = {n: (r3.counts_of(src["schema"].get(n)) if n != "idxlist" else None) for n in ("nested", "flat")}
        err = {n: src["schema"][n]["__error__"] for n in ("nested", "flat", "idxlist") if isinstance(src["schema"].get(n), dict) and "__error__" in src["schema"][n]}
        if "idxlist" in src["schema"] and src["schema"]["idxlist"] == r3.declared_idxdefs(shape):
            idx_ok = True
        else:
            idx_ok = False
        if not good:
            say("INVALID", "R3a", cl, "NO READER SEES THE DECLARED SCHEMA of the source database (declared types/properties/index definitions %s; nested %s, flat %s; errors %s): "
                "the check is vacuous here" % (dc, got["nested"], got["flat"], json.dumps(err)[:300]))
            continue
        say("PASS", "R3a", cl, "the source database reads as the declared schema: types/properties/index definitions %s under readers %s%s" %
            (dc, ",".join(good), " and idxlist" if idx_ok else " (idxlist reader differs from the declared definitions: %s)" % json.dumps(src["schema"].get("idxlist"))[:200]))
        use = good + (["idxlist"] if idx_ok else [])
        # R3 and R1
        imp = dg["imp"]
        if imp is None or "import" not in ph or not ph["import"].get("ok"):
            say("INCOMPLETE", "R3", cl, "no usable import to compare (import row ok=%s)" % ph.get("import", {}).get("ok"))
        else:
            allfound, unseen, per = [], [], []
            for n in use:
                d = readers_diff(n, src["schema"][n], imp["schema"].get(n))
                if d is None:
                    unseen.append(n)
                else:
                    allfound += ["[%s] %s" % (n, x) for x in d]
                    per.append(len(d))
            n_cmp += 1
            if unseen:
                say("INVALID", "R3", cl, "reader(s) %s failed on the imported database: %s" % (",".join(unseen), json.dumps(imp["schema"])[:300]))
            elif allfound:
                say("FAIL", "R3", cl, "schema differs after import: %d of %d definitions (types, properties, index definitions): %s" % (max(per), sum(dc), " | ".join(allfound)[:800]))
            else:
                n_pass += 1
                say("PASS", "R3", cl, "0 of %d definitions differ after import (types %d, properties %d, index definitions %d; readers %s)" % (sum(dc), dc[0], dc[1], dc[2], ",".join(use)))
            if src["counts"] != imp["counts"]:
                say("FAIL", "R1", cl, "record counts differ: source %s, import %s" % (json.dumps(src["counts"]), json.dumps(imp["counts"])))
            else:
                say("PASS", "R1", cl, "0 of %d records differ in count per type (%s)" % (sum(src["counts"].values()), json.dumps(src["counts"])))
        # R6 information: what the export file holds
        ex = ph.get("export", {})
        if ex.get("ok"):
            say("INFO", "R6", cl, "export schema line: found=%s types=%s index entries=%s LSM_VECTOR in line=%s (%s bytes)" %
                (ex.get("schema_line_found"), ex.get("schema_line_types"), ex.get("schema_line_index_entries"), ex.get("schema_line_has_lsm_vector"), ex.get("schema_line_bytes")))
        # R7 negative controls
        for kind, which, want in (("idx", "src_idx", "index "), ("type", "src_type", "property ")):
            c = dg[which]
            m = ph.get("mutate:" + kind)
            if c is None or m is None or not m.get("ok"):
                say("INCOMPLETE", "R7", cl, "negative control %s did not run (%s)" % (kind, str((m or {}).get("error"))[:160]))
                continue
            bad, seen = [], []
            for n in good:
                d = readers_diff(n, src["schema"][n], c["schema"].get(n))
                if d is None:
                    bad.append("%s: reader failed on the control" % n)
                elif len(d) != 1 or not d[0].startswith(want) or ("missing" not in d[0] if kind == "idx" else "declared type" not in d[0]):
                    bad.append("%s: %s" % (n, d))
                else:
                    seen.append("[%s] %s" % (n, d[0]))
            if idx_ok and kind == "idx":
                d = diff_idxlist(src["schema"]["idxlist"], c["schema"].get("idxlist", [])) if isinstance(c["schema"].get("idxlist"), list) else None
                if d is None or len(d) != 1:
                    bad.append("idxlist: %s" % d)
                else:
                    seen.append("[idxlist] " + d[0])
            if bad:
                say("FAIL", "R7", cl, "negative control '%s' (%s) NOT CAUGHT as exactly 1 difference: %s. THE CHECK IS NOT TRUSTED: every PASS above is void" % (kind, m.get("mutation"), "; ".join(bad)[:500]))
                say("INVALID", "R7", cl, "negative control failed")
            else:
                say("PASS", "R7", cl, "negative control '%s' (%s) CAUGHT as exactly 1 difference: %s" % (kind, m.get("mutation"), " | ".join(seen)))
    # R15 identity, R14 cells
    for w, s in sorted(idents.items()):
        vs = {(a, b, c) for a, b, c in s}
        engines = {b for _a, b, _c in vs}
        ok = all(a == WHEEL_VERSION and c is True for a, _b, c in vs) and len(engines) == 1
        say("INFO" if ok else "INVALID", "R15", w, "wheel %s, engine %s, backend_ok %s" % (sorted({str(a) for a, _b, _c in vs}), sorted({str(b)[:80] for b in engines}), sorted({str(c) for _a, _b, c in vs})))
    for (w, sz), n in sorted(per_wheel.items()):
        if n < want_cells:
            say("INCOMPLETE", "R14", "%s/%d" % (w, sz), "%d of %d cells present" % (n, want_cells))
    worst = max([SEV[k] for k, *_ in LINES] + [0])
    verdict = {3: "INVALID", 2: "INCOMPLETE", 1: "FAIL", 0: "PASS"}[worst]
    counts = defaultdict(int)
    for k, *_ in LINES:
        counts[k] += 1
    print("VERDICT export-import-r3-20261112 %s: %s (%s; R3 compared %d cell pairs, %d passed)" % (",".join(args), verdict, ", ".join("%s=%d" % (k, counts[k]) for k in ("PASS", "FAIL", "INVALID", "INCOMPLETE", "INFO")), n_cmp, n_pass))
    return 0 if verdict in ("PASS", "FAIL") else 1


if __name__ == "__main__":
    sys.exit(main())
