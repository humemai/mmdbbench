#!/usr/bin/env python3
"""Compare ts_diff.py outputs against the DuckDB reference, variant by variant, on the lane's digest.

    python3 ts_cmp.py out/ts_diff_duckdb_ref.json out/ts_diff_doc_pin.json [...]

For every variant: equal digests (Q_DIGEST: instants coerced to epoch seconds,
measures compared to six significant digits, counts exact) or the first rows
of both answers.
"""
import json
import sys

ref = json.load(open(sys.argv[1]))
out = {"ref": sys.argv[1], "arms": {}}
for path in sys.argv[2:]:
    d = json.load(open(path))
    bad, err = [], []
    for k, r in ref["answers"].items():
        a = d["answers"].get(k)
        if a is None or "error" in a:
            err.append((k, (a or {}).get("error", "missing")))
            continue
        if a["digest"]["digest"] != r["digest"]["digest"]:
            bad.append({"variant": k, "arm": a["digest"], "ref": r["digest"]})
    out["arms"][path] = {"engine": d.get("engine"), "n_points": d.get("n_points"), "variants": len(ref["answers"]),
                         "disagree": len(bad), "errors": len(err), "examples": bad[:20], "error_examples": err[:10]}
    print(path.split("/")[-1], d.get("engine", "")[:70], "variants", len(ref["answers"]), "disagree", len(bad), "errors", len(err))
    for b in bad[:20]:
        print("   ", b["variant"], "| arm", b["arm"]["n"], b["arm"]["sample"][:90], "| ref", b["ref"]["n"], b["ref"]["sample"][:90])
    for e in err[:5]:
        print("   ERR", e)
json.dump(out, open(sys.argv[1].replace("_ref.json", "_cmp.json"), "w"), indent=1, default=str)
