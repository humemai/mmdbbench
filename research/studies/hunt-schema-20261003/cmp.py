#!/usr/bin/env python3
"""Group SchemaMatrix rows by (type, input) and print the combinations whose paths disagree.

usage: cmp.py matrix.tsv [--paths regex] [--exclude regex] [--types regex] [--all]
Outcome normalisation: ERR/READERR keep only the exception class; OK keeps class:value.
"""
import re
import sys
from collections import defaultdict, OrderedDict

args = sys.argv[1:]
path = args[0]
opt = {}
i = 1
while i < len(args):
    if args[i] == "--all":
        opt["all"] = True
        i += 1
    else:
        opt[args[i][2:]] = args[i + 1]
        i += 2

rows = defaultdict(OrderedDict)
for line in open(path):
    if not line.startswith("R\t"):
        continue
    _, t, inp, p, outcome = line.rstrip("\n").split("\t", 4)
    if "paths" in opt and not re.search(opt["paths"], p):
        continue
    if "exclude" in opt and re.search(opt["exclude"], p):
        continue
    if "types" in opt and not re.fullmatch(opt["types"], t):
        continue
    rows[(t, inp)][p] = outcome


def norm(o):
    if o.startswith("ERR ") or o.startswith("READERR "):
        kind = o.split(" ", 1)[0]
        if "ParsingException" in o or "SyntaxException" in o or "ParseException" in o.split("<-")[0]:
            return "PARSE"
        return kind
    return o


n_combo = 0
n_dis = 0
for (t, inp), paths in rows.items():
    n_combo += 1
    groups = defaultdict(list)
    for p, o in paths.items():
        groups[norm(o)].append(p)
    if len(groups) > 1 or opt.get("all"):
        n_dis += 1
        print(f"== {t} | {inp}")
        for o, ps in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            print(f"   {len(ps):2d} {o[:150]}")
            print(f"        {' '.join(ps)}")
print(f"# combos={n_combo} disagreeing={n_dis}")
