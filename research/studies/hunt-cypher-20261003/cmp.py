#!/usr/bin/env python3
"""Compare two canonical JSONL result files (A = ArcadeDB, B = Neo4j or another ArcadeDB mode).

usage: cmp.py queries.jsonl A.jsonl B.jsonl [--show N] [--labels A,B]
Rows are compared as multisets unless the query is marked "ordered".
"""
import collections
import json
import math
import sys


def canon(v, numloose=False):
    if v is None:
        return ("null",)
    if isinstance(v, bool):
        return ("B", v)
    if isinstance(v, str):
        return ("S", v)
    if isinstance(v, list):
        return ("L", tuple(canon(x, numloose) for x in v))
    if isinstance(v, dict):
        if "I" in v and len(v) == 1:
            return ("F", float(v["I"])) if numloose else ("I", v["I"])
        for tag, sig in (("F", 10), ("FL", 6), ("D", 10)):
            if tag in v and len(v) == 1:
                x = float(v[tag])
                if math.isnan(x) or math.isinf(x):
                    return ("F", str(x))
                if x == 0:
                    return ("F", 0.0)
                return ("F", float(f"{x:.{sig}g}"))
        if "M" in v:
            return ("M", tuple(sorted((k, canon(x, numloose)) for k, x in v["M"].items())))
        if "N" in v:
            return ("N", canon(v["N"], numloose))
        if "R" in v:
            return ("R", canon(v["R"], numloose), v.get("t"))
        if "P" in v:
            return ("P", tuple(canon(x, numloose) for x in v["P"]))
        return ("X", json.dumps(v, sort_keys=True))
    return ("?", repr(v))


def crow(r, numloose=False):
    return tuple(sorted((k, canon(x, numloose)) for k, x in r.items()))


def bagify(c):
    if isinstance(c, tuple) and c and c[0] == "L":
        return ("L", tuple(sorted((bagify(x) for x in c[1]), key=repr)))
    if isinstance(c, tuple) and c and c[0] == "M":
        return ("M", tuple((k, bagify(x)) for k, x in c[1]))
    return c


def same_rows(a, b, ordered, numloose=False, bag=False):
    ca = [crow(r, numloose) for r in a]
    cb = [crow(r, numloose) for r in b]
    if bag:
        ca = [tuple((k, bagify(x)) for k, x in r) for r in ca]
        cb = [tuple((k, bagify(x)) for k, x in r) for r in cb]
    if ordered:
        return ca == cb
    return collections.Counter(ca) == collections.Counter(cb)


def compare(q, ra, rb):
    """returns None if same, else a class string"""
    ordered = q.get("ordered", False)
    bag = q.get("bag", False)
    ea, eb = "err" in ra, "err" in rb
    if ea and eb:
        return None
    if ea or eb:
        return "error-only-" + ("A" if ea else "B")
    if "rows" in ra:
        if same_rows(ra["rows"], rb["rows"], ordered, bag=bag):
            return None
        if same_rows(ra["rows"], rb["rows"], ordered, numloose=True, bag=bag):
            return "numtype"
        if not ordered:
            return "rows"
        if same_rows(ra["rows"], rb["rows"], False, bag=bag):
            return "order"
        return "rows"
    out = []
    for part in ("w", "r"):
        if not same_rows(ra[part], rb[part], ordered and part == "r", bag=bag):
            out.append(part)
    return None if not out else "write-" + "".join(out)


def short(x, n=700):
    s = json.dumps(x)
    return s if len(s) <= n else s[:n] + "..."


def main():
    qpath, apath, bpath = sys.argv[1:4]
    show = 1000
    labels = ("A", "B")
    if "--show" in sys.argv:
        show = int(sys.argv[sys.argv.index("--show") + 1])
    if "--labels" in sys.argv:
        labels = tuple(sys.argv[sys.argv.index("--labels") + 1].split(","))
    qs = {}
    order = []
    for line in open(qpath):
        if line.strip():
            q = json.loads(line)
            qs[q["id"]] = q
            order.append(q["id"])
    ra = {json.loads(l)["id"]: json.loads(l)["res"] for l in open(apath) if l.strip()}
    rb = {json.loads(l)["id"]: json.loads(l)["res"] for l in open(bpath) if l.strip()}
    classes = collections.Counter()
    shown = 0
    both_err = 0
    for qid in order:
        if qid not in ra or qid not in rb:
            classes["missing"] += 1
            continue
        if "err" in ra[qid] and "err" in rb[qid]:
            both_err += 1
        c = compare(qs[qid], ra[qid], rb[qid])
        if c is None:
            classes["same"] += 1
            continue
        classes[c] += 1
        if shown < show:
            shown += 1
            print(f"### {qid} [{c}] {qs[qid]['q']}" + (f"  || READBACK {qs[qid]['readback']}" if "readback" in qs[qid] else ""))
            if "params" in qs[qid]:
                print(f"    params: {json.dumps(qs[qid]['params'])}")
            print(f"    {labels[0]}: {short(ra[qid])}")
            print(f"    {labels[1]}: {short(rb[qid])}")
    print(f"SUMMARY {dict(classes)} (both-error {both_err}) total {len(order)}")


if __name__ == "__main__":
    main()
