#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""fam_w.py CASES PREFIX -> family counts of CANDIDATE cases (by statement features) and the leftovers"""
import json, re, sys, collections
cs = {}
for l in open(sys.argv[1]): c = json.loads(l); cs[c["id"]] = c
cl = [json.loads(l) for l in open(sys.argv[2] + ".class.jsonl")]
def fam(c):
    a = c["arc"]; t = c["tmpl"]
    if re.search(r"(=|>|<|>=|<=|SET \w+ =) \(SELECT", a): return "scalar-subquery"
    if t in ("upd_swap", "upd_multi", "upd_misc") and re.search(r"SET [^W]*, ", a): return "sequential-SET"
    if t in ("ins_default", "ups") and "null" in a: return "explicit-NULL-default"
    if t == "ins_selfsel": return "insert-select-self"
    if t == "upd_str" and "replace" in a: return "replace-on-NULL"
    if t == "upd_strint": return "length-on-NULL"
    if t == "halloween": return "halloween"
    return "other:" + t
F = collections.defaultdict(list)
for r in cl:
    if r["class"] in ("CANDIDATE", "INDEX-SELF", "TIMEOUT"): F[(r["class"], r["sub"].split(";")[0][:20], fam(cs[r["id"]]))].append(r["id"])
for k, v in sorted(F.items(), key=lambda kv: -len(kv[1])): print(len(v), k, v[:3])
