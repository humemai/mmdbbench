#!/usr/bin/env python3
"""probe.py VARIANT < queries.txt : runs each line on a tiny 12-row T / 5-row U in ArcadeDB (fresh DB) and prints rows (with Java classes)."""
import json, subprocess, sys, os
F = os.path.dirname(os.path.abspath(__file__))
import json as _j
rows = _j.load(open(os.environ["PROBE_DATA"]))["T"] if os.environ.get("PROBE_DATA") else [{"id": i, "i": (i % 5 - 2) if i % 7 else None, "l": 9007199254740993 * (i % 2), "d": i * 0.5 - 1, "s": ["a", "B", "", "ab c", None, "ä_b%"][i % 6], "b": [True, False, None][i % 3], "g": i % 3} for i in range(12)]
U = _j.load(open(os.environ["PROBE_DATA"]))["U"] if os.environ.get("PROBE_DATA") else [{"id": i, "k": i, "v": i * 1.5, "w": "x%d" % i} for i in range(5)]
qs = [l.rstrip("\n") for l in sys.stdin if l.strip()]
req = {"variant": sys.argv[1], "data": {"T": rows, "U": U}, "queries": qs, "raw": True}
env = dict(os.environ, ARC_I="-i")
p = subprocess.run(["taskset", "-c", "12-15", f"{F}/arc.sh", "serve", "/s/probe-db"], input=json.dumps(req) + "\n", capture_output=True, text=True, env=env)
try:
    resp = json.loads(p.stdout.strip().splitlines()[-1])
except Exception:
    print(p.stdout[-2000:], p.stderr[-2000:]); sys.exit(1)
if "setup_err" in resp: print(resp); sys.exit(1)
for q, r in zip(qs, resp["results"]):
    print("Q:", q)
    if r["ok"]: print("   ", json.dumps(r["rows"], ensure_ascii=False)[:300], json.dumps(r.get("types", [])[:1]))
    else: print("   ERR", r["err"][:200])
