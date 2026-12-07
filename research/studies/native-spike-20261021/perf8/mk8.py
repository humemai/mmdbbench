#!/usr/bin/env python3
"""Writes ../REPORT-8.md from the files in this folder: out8/*.log (nv8.py runs), split-*.out (probe8.py), jvm-*.txt (Probe8.java), parity-*.tsv, build facts.
Every number in the report is read from those files here; the text around them states no figure."""
import glob, json, os, re, statistics, subprocess, datetime
H = os.path.dirname(os.path.abspath(__file__)); os.chdir(H)
P8 = os.path.expanduser("~/build-scratch/native-lib/p8perf")
def nv8(path):
    for l in open(path, errors="ignore"):
        i = l.find("NV8 {")
        if i >= 0: return json.loads(l[i + 4:])
def p8(path):
    if not os.path.exists(path): return None
    t = open(path, errors="ignore").read(); i = t.find("P8 {")
    return json.loads(t[i + 3:]) if i >= 0 else None
out = []; w = out.append
w("<!-- REMOVE WHEN: the native go/no-go is decided and recorded in DECISIONS; fold the numbers there. -->")
w("# Native image, phase 8: the bulk-write gap (generated %s by perf8/mk8.py)\n" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
w("Untimed laptop work (cores 12-13), NOT ab.py: directions only. Every number below is read from files in `perf8/` (`out8/`, `split-*.out`, `jvm-*.txt`, `parity-*.tsv`, `build-*.done`). Branch `native-perf8` (off `native-perf`), worktree `wt-native-perf8`.\n")
# --- builds
w("## Images")
for tag in ("a", "c", "b"):
    d = os.path.join(P8, "build-%s.done" % tag); so = os.path.join(P8, tag, "libarcadedb.so")
    line = open(d).read().strip() if os.path.exists(d) else "no build record"
    sz = "%.1f MB" % (os.path.getsize(so) / 1e6) if os.path.exists(so) else "no image"
    sha = subprocess.run(["sha256sum", so], capture_output=True, text=True).stdout[:16] if os.path.exists(so) else ""
    w("- image `%s`: %s; %s; sha256 %s" % (tag, line, sz, sha))
w("- `a`: phase 7 recipe (CE 25.4.4.1.1, -O2, -H:-VectorAPISupport) plus the phase 8 entry points. `b`: `a` plus the inlining budget flags in chain8.sh (`-H:BaseTargetSpending`, `-H:CallGraphSizeLimit`, `-H:MaximumInliningSize`, `-H:TrivialInliningSize`, `-H:MaxNodesInTrivialMethod`).")
for f in sorted(glob.glob("smoke-*.out")):
    r = [l for l in open(f, errors="ignore") if "SMOKE8" in l]
    w("- smoke test `%s`: %s" % (f, r[-1].strip() if r else "no result"))
w("")
# --- cost split
w("## Cost split of one per-row `INSERT INTO T SET id=?, grp=?, cat=?, val=?` (us per row, 100k rows, 10k-row transactions)")
cols = [("img1 (phase 7) old path", "split-p7.out", ""), ("image a, old path", "split-a.out", ""), ("image a, phase 8 path", "split-a.out", "cmd_")]
rows = [("Python: encode_params + bytes", "py_prep_us", "cmd_py_prep_us"), ("Python+ctypes: the exec crossing (includes the Java time below)", "py_cross_us", "cmd_py_cross_us"),
        ("Python: json.loads of the reply", "py_loads_us", None), ("Python: result-set object", "py_rs_us", "cmd_py_rs_us"), ("Python: close (a crossing, or a list append)", "py_close_us", "cmd_py_close_us"),
        ("Java: decode of the text arguments", "java_args_us", "cmd_java_args_us"), ("Java: params JSON parse", "java_json_us", "cmd_java_json_us"),
        ("Java: engine call (parse, plan, insert)", "java_engine_us", "cmd_java_engine_us"), ("Java: reply / cursor registration", "java_reply_us", "cmd_java_reply_us"),
        ("total, instrumented pass", "split_total_us", "cmd_split_total_us"), ("total, plain loop as nv.py", "full_total_us", None)]
data = {k: p8(f) for k, f, _ in cols}
w("| step | img1 old path | image a old path | image a phase 8 path |"); w("|---|---|---|---|")
for label, old, new in rows:
    v = []
    for name, (_, f, pre) in zip(("p7", "a-old", "a-new"), cols):
        d = data[cols[[c[0] for c in cols].index(_)][0]] if False else p8(f)
        key = new if pre == "cmd_" else old
        v.append(str(d.get(key)) if d and key and key in d else "-")
    w("| %s | %s |" % (label, " | ".join(v)))
d = p8("split-a.out") or {}
w("\nBare crossing (image a): `arcadedb_n_tx` mark + decode %s us, `arcadedb_n_rs_close` %s us; Python `encode_params` alone %s us." % (d.get("bare_crossing_tx_mark_us"), d.get("bare_crossing_rs_close_us"), d.get("py_encode_params_us")))
j = p8("split-jpype.out")
if j: w("JPype, same loop: full path %s us per row; raw `database.command` per row (no wrapper) %s us." % (j.get("full_total_us"), j.get("jpype_raw_total_us")))
w("\nJVM (JIT) engine alone, no bridge, no Python (Probe8.java, three/four passes of 100k rows, us per row; the first pass includes JIT warm-up):")
for f in sorted(glob.glob("jvm-*.txt")):
    for l in open(f, errors="ignore"):
        if "P8J" in l: w("- `%s`: %s" % (f, l[l.index("P8J"):].strip()))
w("")
# --- ladder
runs = {}
for f in sorted(glob.glob("out8/*.log")):
    m = re.match(r"out8/(\w+)-(\w+)-r(\d)\.log", f); r = nv8(f)
    if m and r: runs.setdefault((m.group(1), m.group(2)), []).append(r)
def secs(r): return r.get("load_s", r.get("edges_s"))
def table(wl, order, title):
    w("## " + title); w("| config | run 1 s | run 2 s | mean s | vs JPype | Java engine us/call | Java json us | Java args+reply us |"); w("|---|---|---|---|---|---|---|---|")
    base = None
    if (wl, "jpype") in runs: base = statistics.mean(secs(r) for r in runs[(wl, "jpype")])
    for tag in order:
        rs = runs.get((wl, tag))
        if not rs: continue
        s = [secs(r) for r in rs]; m = statistics.mean(s)
        r0 = rs[-1]; e = r0.get("java_engine_us", "-"); jj = r0.get("java_json_us", "-")
        ar = round(r0["java_args_us"] + r0["java_reply_us"], 2) if "java_args_us" in r0 else "-"
        w("| %s | %s | %s | %.2f | %s | %s | %s | %s |" % (tag, s[0], s[1] if len(s) > 1 else "-", m, "%.2fx" % (m / base) if base else "-", e, jj, ar))
    w("")
lad = {"jpype": "JPype", "p7": "phase 7 image img1 + glue as in phase 7", "a0": "image a, every phase 8 glue switch off", "a1": "a0 + fast parameter encoding", "a2": "a1 + arcadedb_n_cmd (cursor id as a long)", "a3": "a2 + batched result-set closes (all phase 8 glue levers)", "b3": "image b (inlining flags), all glue levers", "a3xmn256": "a3 with -Xmn256m", "a3xmn1g": "a3 with -Xmn1g", "a3": "a3: all glue levers on image a", "many": "", "a3off": "image a, insert_many per row (old path)"}
w("Legend: " + "; ".join("`%s` %s" % (k, v) for k, v in lad.items() if v) + ".\n")
table("row", ["jpype", "p7", "a0", "a1", "a2", "a3", "b3", "a3xmn256", "a3xmn1g"], "Per-row INSERT, 1M rows (nv.py `sql` load), seconds")
table("many", ["a3"], "Same INSERT, 10k statements per crossing (`_command_many`, experimental), seconds")
table("im", ["jpype", "a3off", "a3", "b3"], "`insert_many`, 1M dict rows, seconds")
table("edge", ["jpype", "p7", "a0", "a3", "b3"], "Per-row CREATE EDGE FROM (SELECT) TO (SELECT) (nv.py graph), seconds for N edges")
table("edgemany", ["a3"], "Same edges, 10k statements per crossing, seconds")
# --- vector build (img2 fix)
w("## Vector build, 100k vectors, untimed (load / build / 1,000 searches, seconds)")
w("| run | load s | build s | search s |"); w("|---|---|---|---|")
for f in sorted(glob.glob("vec-*.log")):
    t = open(f, errors="ignore").read(); m = re.search(r"LOAD_S=([\d.]+) BUILD_S=([\d.]+) SEARCH_S=([\d.]+)", t)
    w("| %s | %s |" % (f[4:-4], " | ".join(m.groups()) if m else "no result (" + t.strip()[-80:].replace("\n", " ") + ")"))
for f in sorted(glob.glob("sha-*.txt")):
    l = open(f).read().split("\n"); w("- `%s`: image sha256 %s, img1 %s: %s" % (f, l[0][:16], l[1][:16], "bytes differ" if l[0][:64] != l[1][:64] else "IDENTICAL"))
w("")
# --- parity
w("## Parity (tests/ file by file, `parity.py`, native backend)")
for f in sorted(glob.glob("parity-*.tsv")):
    tot = {k: 0 for k in ("passed", "failed", "error", "notyet", "na_jvm", "skipped")}; failing = []
    lines = open(f).read().splitlines()
    hdr = lines[0].split("\t")
    for l in lines[1:]:
        c = l.split("\t")
        if len(c) < len(hdr): c += [""] * (len(hdr) - len(c))
        for k in tot: tot[k] += int(c[hdr.index(k)] or 0)
        if c[hdr.index("failing_tests")]: failing.append(c[0] + ": " + c[hdr.index("failing_tests")][:200])
    w("- `%s`: %s" % (f, tot))
    for x in failing: w("  - " + x)
w("")
open("../REPORT-8.md", "w").write("\n".join(out) + "\n")
print("wrote ../REPORT-8.md", len(out), "lines")
