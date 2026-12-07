#!/usr/bin/env python3
"""tags.py PREFIX [CLASS] [TAG]  : coarse cause tags (regex on the query text) for CANDIDATE / NOTE rows; prints counts and the untagged residual (or the rows of one TAG)"""
import json, re, sys, collections
P = sys.argv[1]; cls = sys.argv[2] if len(sys.argv) > 2 else "CANDIDATE"; want = sys.argv[3] if len(sys.argv) > 3 else None
TAGS = [("not-like", r"NOT LIKE|NOT \(s LIKE"), ("not-in-subquery", r"NOT IN \(SELECT"), ("in-subquery", r" IN \(SELECT"), ("utf16-length/substring/left/indexOf", r"s\.(length|substring|left|indexOf)\("),
        ("str-case/trim/replace", r"s\.(toUpperCase|toLowerCase|trim|replace)\("), ("unguarded-null-arith", r"^SELECT (id AS c0, )?(.* )?(-?[idlg] [-+*] |-[idlg]\b|[idlg] % |d / |coalesce)|WHERE \(?-?[idlg] [-+*%] |WHERE d [-+*/] ")]
c = collections.Counter(); rows = collections.defaultdict(list)
for l in open(P + ".class.jsonl", encoding="utf-8"):
    r = json.loads(l)
    if r["class"] != cls: continue
    t = next((n for n, rx in TAGS if re.search(rx, r["q"])), "UNTAGGED"); c[t] += 1; rows[t].append(r)
print(dict(c))
for r in rows[want or "UNTAGGED"][:40]: print(r["id"], r["tmpl"], r["sub"], "|", r["q"][:230])
