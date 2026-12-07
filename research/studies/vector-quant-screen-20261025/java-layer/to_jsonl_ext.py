#!/usr/bin/env python3
# REMOVE WHEN: the reopen study is decided (see run_ab_ext.sh). Written 2026-10-28; to_jsonl_java.py is not edited.
"""to_jsonl_ext.py DIR [--clean] [--dim D]: DIR/<arm>.reopen.<round>.{json,meta,log} -> DIR/fig-<stat>-<A>-vs-<B>.jsonl for tools/ab.py (A = baseline, lower is better for every figure).
Figures are read from each run's own RESULT line (phase reopen; the JMH score is not used, it also times the untimed answer check): cold (ms: load + open + first query), cold2 (through the second query), load, open, first (q1), second (q2), third (q3), cpu (process CPU seconds of
the body), rss / rssanon / rssfile (MB after the third query). Pairs as to_jsonl_java.py: jv-FP32 vs each jv arm, ad-NONE vs each ad arm, jv-FP32 vs ad-NONE, jv-PQ<S> vs ad-PQ<S>, lu-FP32 vs each lu arm, jv-FP32 vs lu-FP32, jv-PQ<dim/8> vs lu-BBQ1.
--clean also runs ab.py --noise per figure and prints 'MINCLEAN n', then each figure's verdict lines."""
import glob, json, os, re, subprocess, sys
d = sys.argv[1]
dim = int(sys.argv[sys.argv.index("--dim") + 1]) if "--dim" in sys.argv else 0
KEYS = (("cold_ms", "cold"), ("cold2_ms", "cold2"), ("load_ms", "load"), ("open_ms", "open"), ("q1_ms", "first"), ("q2_ms", "second"), ("q3_ms", "third"), ("cpu_s", "cpu"), ("rss_mb", "rss"), ("rss_anon_mb", "rssanon"), ("rss_file_mb", "rssfile"))
vals = {}   # stat -> {(arm, round): (value, meta)}
def result_rows(path):
    out = []
    try:
        for line in open(path, errors="replace"):
            m = re.search(r"RESULT (\{.*\})\s*$", line)
            if m:
                try: out.append(json.loads(m.group(1)))
                except ValueError: pass
    except OSError: pass
    return out
for f in glob.glob(f"{d}/*.reopen.*.json"):
    arm, metric, k = os.path.basename(f).split(".")[:3]
    if not os.path.exists(f[:-5] + ".meta"): continue
    meta = json.load(open(f[:-5] + ".meta"))
    for r in result_rows(f[:-5] + ".log"):
        if r.get("phase") != "reopen": continue
        for key, st in KEYS:
            if key in r: vals.setdefault(st, {})[(arm, int(k))] = (r[key], meta)
arms = sorted({a for v in vals.values() for (a, _) in v})
pairs = [("jv-FP32", a) for a in arms if a.startswith("jv-") and a != "jv-FP32"] + [("ad-NONE", a) for a in arms if a.startswith("ad-") and a != "ad-NONE"] + [("jv-FP32", "ad-NONE")]
pairs += [(a, "ad-" + a[3:]) for a in arms if re.fullmatch(r"jv-PQ\d+", a) and "ad-" + a[3:] in arms]
pairs += [("lu-FP32", a) for a in arms if a.startswith("lu-") and a != "lu-FP32"] + [("jv-FP32", "lu-FP32")]
if dim: pairs += [(f"jv-PQ{dim // 8}", "lu-BBQ1")]
figs = []
for stat, v in sorted(vals.items()):
    for a, b in pairs:
        rows = [{"round": k, "arm": "A" if arm == a else "B", "value": s, **m} for (arm, k), (s, m) in sorted(v.items(), key=lambda x: x[0][1]) if arm in (a, b)]
        if any(r["arm"] == "A" for r in rows) and any(r["arm"] == "B" for r in rows):
            name = f"{d}/fig-{stat}-{a}-vs-{b}.jsonl"
            with open(name, "w") as o:
                for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
            figs.append((name, stat))
if "--clean" in sys.argv:
    tools = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py")
    noise = os.path.expanduser("~/build-scratch/laptop_noise.jsonl"); mins = []; out = []
    for j, stat in figs:
        r = subprocess.run([sys.executable, tools, j] + (["--noise", noise] if os.path.exists(noise) else []), capture_output=True, text=True).stdout
        m = re.search(r"clean pairs (\d+)", r); mins.append(int(m.group(1)) if m else 0)
        out.append(f"== {os.path.basename(j)[4:-6]}\n" + "\n".join(l for l in r.splitlines() if re.search(r"clean pairs|VERDICT|median|interval|ratio|COLLISION|OTHER-BENCH", l)))
    print(f"MINCLEAN {min(mins) if mins else 0}"); print("\n".join(out))
