#!/usr/bin/env python3
"""gen_data_edge.py OUT_EDGE.json OUT_DUP.json : two degenerate data sets derived from out/data.json.
edge = 40 rows, i and d all NULL, g constant, U empty.   dup = 12000 rows with very few distinct values (long index postings, many duplicates)."""
import json, random, sys
rnd = random.Random(5); d = json.load(open("out/data.json", encoding="utf-8"))
edge = {"T": [dict(r, i=None, d=None, g=1, id=k) for k, r in enumerate(d["T"][:40])], "U": []}
json.dump(edge, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
S = ["", "a", "ab", None, "A"]
dup = {"T": [{"id": k, "i": rnd.choice([0, 1, 1, 2, None, -1]), "l": rnd.choice([0, 2 ** 53, None]), "d": rnd.choice([0.5, 1.5, None, 0.0]), "s": rnd.choice(S), "b": rnd.choice([True, False, None]), "g": rnd.choice([0, 1, None])} for k in range(12000)],
       "U": d["U"]}
json.dump(dup, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
