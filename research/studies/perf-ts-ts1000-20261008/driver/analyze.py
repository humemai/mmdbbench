import json, sys, subprocess, os, statistics
raw = sys.argv[1]; tag = sys.argv[2]
AB = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py")
NOISE = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
rows = [json.loads(l) for l in open(raw)]
keys = [k for k in rows[0]["res"] if "." in k and isinstance(rows[0]["res"][k], dict)]
print("digests:", {k: sorted({r["res"][k].get("digest") for r in rows}) for k in keys if "digest" in rows[0]["res"][k]})
for k in keys:
    for m in ("wall", "cpu"):
        if m not in rows[0]["res"][k]: continue
        fn = f"{tag}.{k}.{m}.jsonl"
        with open(fn, "w") as f:
            for r in rows:
                f.write(json.dumps({"round": r["round"], "arm": r["arm"], "value": r["res"][k][m], "pkg_c": r["pkg_c"], "throttle": r["throttle"], "t0": r["t0"], "t1": r["t1"], "ts": r["ts"]}) + "\n")
        med = {a: statistics.median(r["res"][k][m] for r in rows if r["arm"] == a and r["round"] > 0) for a in "AB"}
        out = subprocess.run(["python3", AB, fn, "--noise", NOISE], capture_output=True, text=True).stdout.strip().splitlines()
        rd = {a: (statistics.median(r["res"][k]["read"] for r in rows if r["arm"]==a and r["round"]>0) if "read" in rows[0]["res"][k] else None) for a in "AB"}
        print(f"{k} {m}: A(26.10.1 bindings) {med['A']:.1f} ms, B(main bindings) {med['B']:.1f} ms; read A {rd['A']} B {rd['B']}")
        print("   " + " | ".join(l for l in out if l.startswith(("median", "VERDICT", "clean", "dropped"))))
