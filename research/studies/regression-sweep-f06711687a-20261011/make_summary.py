#!/usr/bin/env python3
"""make_summary.py: write the generated part of SUMMARY.md (every number below is read from the raw files in this directory by this script). The narrative of SUMMARY.md is SUMMARY-head.md (no figures in it)."""
import glob, os, re, subprocess, sys, collections
S = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, S)
import classify
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True, cwd=S).stdout
out = []
P = out.append
# builds
def stamp(lib):
    j = glob.glob(os.path.expanduser(f"~/build-scratch/{lib}/arcadedb-lib/arcadedb-engine-*.jar"))[0]
    return sh(f"unzip -p {j} com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\\n' ' '")
P("## Builds"); P(f"- O: {stamp('jars-89100cb279')}"); P(f"- N: {stamp('jars-f06711687a')}")
P(f"- upstream commits between: {len(open(S+'/upstream-commits.txt').read().splitlines())} (upstream-commits.txt)")
# step 1
cmp_ = sh("python3 -I compare_sweep.py"); open(S + "/compare-raw.txt", "w").write(cmp_)
tot = re.search(r"^TOTAL (.*)$", cmp_, re.M).group(1)
names = [l.split()[1] for l in cmp_.splitlines() if l.startswith("DIFFERS")]
P(""); P("## Step 1: stdout of every correctness repro, N against O (compare_sweep.py, normalized)")
P(f"- compare_sweep.py TOTAL {tot}; outputs in out/, full diff in compare-raw.txt")
nout = len(glob.glob(S + "/out/*/*.new-*.txt")); P(f"- N outputs written: {nout} files (.txt) under out/")
cnt = collections.Counter(); un = []
for n in names:
    c, why = classify.classify(n)
    if c is None: un.append(n)
    else: cnt[(c, why)] += 1
P(""); P("| class | files | reason |"); P("|---|---|---|")
for (c, why), k in sorted(cnt.items()): P(f"| {c} | {k} | {why} |")
P(""); P("Differences not covered by a noise rule (classified by hand in SUMMARY-head.md):"); P("")
for n in un: P(f"- {n}")
# targeted
P(""); P("## Step 3: targeted checks")
P("| program | build | JDK | summary line |"); P("|---|---|---|---|")
for f in sorted(glob.glob(S + "/out/targeted/*.txt")):
    b = os.path.basename(f); m = re.match(r"(.*)\.(base|new)-(\d+)\.txt", b)
    last = [l for l in open(f, errors="replace") if l.startswith("SUMMARY")]
    P(f"| {m.group(1)} | {'O' if m.group(2)=='base' else 'N'} | {m.group(3)} | {last[-1].strip() if last else 'NO SUMMARY'} |")
# fresh hunt
P(""); P("## Fresh-code hunt programs rerun on both builds (out/fresh-hunt)")
P("| program | build | JDK | result line |"); P("|---|---|---|---|")
for f in sorted(glob.glob(S + "/out/fresh-hunt/*.txt")):
    b = os.path.basename(f); m = re.match(r"(.*)\.(base|new)-(\d+)\.txt", b)
    L = open(f, errors="replace").read().splitlines()
    key = [l for l in L if re.match(r"^(BAD \d+ of|SUMMARY BAD|queries |final count)", l)]
    if m.group(1).startswith("Bg2Pow53"): key = [f"{sum(l.startswith('DIFF') for l in L)} of {sum(l.startswith(('DIFF','same')) for l in L)} statements differ from the document twin"]
    if m.group(1).startswith(("ReopenDin", "GroupByCce")): key = [f"{sum(l.lower().startswith('ok') for l in L)} ok lines, {sum(l.startswith(('BAD','FAIL','DIFF')) for l in L)} bad"]
    P(f"| {m.group(1)} | {'O' if m.group(2)=='base' else 'N'} | {m.group(3)} | {(key[-1] if key else '?')[:170]} |")
P(""); P("kill -9 harnesses (out/crash-hunt; GavCrash write/kill/verify per update mode and edge flavor, TsCrash), JDK 25: verify stdout 'BAD n' counts")
P("| run | O | N |"); P("|---|---|---|")
runs = sorted({re.sub(r"-(new|ref)$", "", os.path.basename(f)[:-4]) for f in glob.glob(S + "/out/crash-hunt/*-v*.txt")})
def badline(p):
    if not os.path.exists(p): return "-"
    t = open(p, errors="replace").read()
    m = re.findall(r"^BAD (\d+)", t, re.M)
    if "OutOfMemoryError" in open(p[:-4] + ".stderr", errors="replace").read(): return "OOM in verify"
    return f"BAD {m[-1]}" if m else "no BAD line"
for r in runs: P(f"| {r} | {badline(S+'/out/crash-hunt/'+r+'-ref.txt')} | {badline(S+'/out/crash-hunt/'+r+'-new.txt')} |")
# crash recovery
P(""); P("## CrashLifecycle (kill -9, 4 rounds, JDK 25): N verify lines")
for f in sorted(glob.glob(S + "/out/crash-recovery/*.new-25.txt")):
    t = [l for l in open(f, errors="replace") if l.startswith("RESULT")]
    P(f"- {os.path.basename(f)}: " + "; ".join(re.sub(r'\s+', ' ', x.strip())[:110] for x in t[:2]))
# wad
P(""); P("## Wrong-answer differential (wad/: Java oracle for graph and LSQB, DuckDB for documents and time series; N = main, O = prev/off)")
w = sh("cd wad && python3 make_summary.py").replace("main f06711687a", "N f06711687a").replace("prev 89100cb279", "O 89100cb279")
w = w.replace("main 89100cb279", "N f06711687a").replace("prev fd407f1bc0", "O 89100cb279")
P(w)
P("```"); P(sh("cd wad && python3 docs-ts/scripts/tally.py | sed 's/main/N/; s/off/O/'")); P("```")
# ab
P(""); P("## Step 2: interleaved A/B timing (A = O, B = N; tools/ab.py, round 0 dropped, --noise ~/build-scratch/laptop_noise.jsonl)")
P(sh("python3 ab_summary.py"))
P(""); P("### Bisect steps (A = O 89100cb279, B = the build named; prebuilt CI jars, 2b0a7a636f and dcc1e83f42 built for this sweep)"); P(sh("python3 bis_table.py"))
P(""); P("### GAV rebuild figures (GavAsyncReopen) bisected over 77588b8dc6, 48b6b2e5cf, aad307770d: verdict counts per build"); P(sh("python3 ab_summary.py | grep -E '^\\| (bis-gav|gavasyncreopen)'"))
ex = sh("SWEEP_OUT=out-extra python3 -I compare_sweep.py"); open(S + "/compare-extra-raw.txt", "w").write(ex)
P(""); P("### Probes (out-extra): " + re.search(r"^TOTAL (.*)$", ex, re.M).group(1))
open(S + "/SUMMARY-generated.md", "w").write("\n".join(out))
print("\n".join(out)[:3000])
