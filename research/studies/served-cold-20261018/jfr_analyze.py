#!/usr/bin/env python3
"""Samples of the first HTTP SQL request from JFR runs. Usage: jfr_analyze.py <runs-jfr dir> <image>. Uses the image's own `jfr` tool via a scold- container."""
import sys, json, glob, subprocess, collections, os, datetime, statistics as st
d, image = sys.argv[1], sys.argv[2]
CATS = [  # first match in stack (any frame) wins, ordered most-specific first
 ("class load/define/verify (ClassLoader, jar read)", ("ClassLoader.loadClass", "ClassLoader.defineClass", "BuiltinClassLoader", "URLClassPath", "Class.forName0", "ZipFile", "JarFile")),
 ("ANTLR ATN deserialize/prediction", ("org.antlr.v4.runtime.atn.ATNDeserializer", "ParserATNSimulator", "LexerATNSimulator", "org.antlr.v4")),
 ("SQL function/method registry init", ("SQLFunctionFactory", "SQLMethodFactory", "FunctionRegistry", "DefaultSQLFunctionFactory", "DefaultSQLMethodFactory")),
 ("SQL parse/AST/plan", ("com.arcadedb.query.sql",)),
 ("database open/schema load", ("LocalDatabase", "LocalSchema", "DatabaseFactory", "PageManager", "FileManager")),
 ("HTTP stack (undertow/xnio)", ("io.undertow", "org.xnio")),
 ("result serialization/JSON", ("JsonSerializer", "JSONObject", "com.google.gson", "com.fasterxml")),
 ("auth/password hashing", ("ServerSecurity", "PBKDF2", "SecretKeyFactory", "MessageDigest")),
]
clshare = []; tot = collections.Counter(); ns = []; tops = collections.Counter(); thr = collections.Counter()
for rec in sorted(glob.glob(d + "/*/rec.jfr")):
    rd = os.path.dirname(rec); name = os.path.basename(rd)
    js = f"{rd}/samples.json"
    subprocess.run(f"docker run --rm --name scold-jfrp-{os.getpid()} --user $(id -u):$(id -g) -v {rd}:/out --entrypoint jfr {image} print --json --events jdk.ExecutionSample,jdk.ClassLoad /out/rec.jfr > {js}", shell=True, check=True)
    ev = json.load(open(js))["recording"]["events"]
    # window from jsonl
    lab = name.rsplit("-", 1)[0]
    r = json.loads(open(f"{d}/{lab}.jsonl").readlines()[-1]); w0, w1 = r["jfr_window_ms"]
    c = collections.Counter(); n = 0
    cl = [e for e in ev if e["type"] == "jdk.ClassLoad"]; ev = [e for e in ev if e["type"] == "jdk.ExecutionSample"]
    # class-load time: union of intervals per thread inside the window (nested loads overlap)
    byth = collections.defaultdict(list)
    for e in cl:
        t = datetime.datetime.fromisoformat(e["values"]["startTime"].replace("Z", "+00:00")).timestamp() * 1000
        dur = float(str(e["values"]["duration"]).replace("PT", "").replace("S", "")) * 1000 if isinstance(e["values"]["duration"], str) and e["values"]["duration"].startswith("PT") else float(e["values"]["duration"]) / 1e6
        th = (e["values"].get("eventThread") or {}).get("javaName", "?")
        if t + dur >= w0 and t <= w1: byth[th].append((max(t, w0), min(t + dur, w1)))
    best = 0
    for th, iv in byth.items():
        iv.sort(); u = 0; cur = None
        for a, b in iv:
            if cur is None or a > cur[1]:
                if cur: u += cur[1] - cur[0]
                cur = [a, b]
            else: cur[1] = max(cur[1], b)
        if cur: u += cur[1] - cur[0]
        best = max(best, u); print(f"   {name} thread {th}: class-load union {u:.0f} ms of {w1-w0} ms window ({len(iv)} loads)")
    clshare.append(best / (w1 - w0))
    for e in ev:
        t = datetime.datetime.fromisoformat(e["values"]["startTime"].replace("Z", "+00:00")).timestamp() * 1000
        if not (w0 <= t <= w1): continue
        n += 1
        frames = [f["method"]["type"]["name"] + "." + f["method"]["name"] for f in e["values"]["stackTrace"]["frames"]]
        thr[e["values"]["sampledThread"]["javaName"].split("-")[0] if e["values"]["sampledThread"] else "?"] += 1
        s = " ".join(frames); cat = "other/interpreted-or-uncategorised"
        for cn, keys in CATS:
            if any(k in s for k in keys): cat = cn; break
        c[cat] += 1
        # first com.arcadedb frame from top
        tops[next((f for f in frames if f.startswith("com.arcadedb")), frames[0] if frames else "?")] += 1
    ns.append(n);
    print(f"{name}: window {w1-w0} ms, {n} samples", {k: round(100*v/n) for k, v in c.most_common()})
    for k, v in c.items(): tot[k] += v
N = sum(tot.values())
print("\nPooled over", len(ns), "starts,", N, "samples:")
for k, v in tot.most_common(): print(f"  {100*v/N:4.0f}%  {k}")
print("class-load share of window on busiest thread, per start:", [round(100*x) for x in clshare], "%")
print("threads:", dict(thr))
print("top com.arcadedb frames (leafmost):")
for k, v in tops.most_common(12): print(f"  {100*v/N:4.1f}%  {k}")
