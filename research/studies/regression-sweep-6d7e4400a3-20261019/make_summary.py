#!/usr/bin/env python3
"""make_summary.py: write the generated part of SUMMARY.md (every number below is read from the raw files in this directory by this script). The narrative of SUMMARY.md is SUMMARY-head.md (figures there are copied from this part)."""
import glob, os, re, subprocess, sys, collections
S = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, S)
import classify
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True, cwd=S).stdout
def rd(p): return open(p, errors="replace").read()
out = []
P = out.append
def stamp(lib):
    js = glob.glob(os.path.expanduser(f"~/build-scratch/{lib}/arcadedb-lib/arcadedb-engine-*.jar"))
    if not js:
        return f"({lib} is not on disk; the stamp is in the outputs' headers)"
    j = js[0]
    return sh(f"unzip -p {j} com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\\n' ' '")
P("## Builds"); P(f"- O: {stamp('jars-a77e4fef37')}"); P(f"- N: {stamp('jars-6d7e4400a3')}")
P(f"- 89100cb279 (second reference for the timing figures the previous sweep found slower than it): {stamp('jars-89100cb279')}")
P(f"- upstream commits between O and N: {len(open(S+'/upstream-commits.txt').read().splitlines())} (upstream-commits.txt)")

# ---- step 1
cmp_ = sh("python3 -I compare_sweep.py"); open(S + "/compare-raw.txt", "w").write(cmp_)
tot = re.search(r"^TOTAL (.*)$", cmp_, re.M).group(1)
names = [l.split()[1] for l in cmp_.splitlines() if l.startswith("DIFFERS")]
P(""); P("## Step 1: stdout of every correctness repro, N against O (compare_sweep.py, normalized)")
P(f"- compare_sweep.py TOTAL {tot}; outputs in out/, full diff in compare-raw.txt; O = the previous sweep's outputs of a77e4fef37 (same scripts, same settings, read in place)")
P(f"- N outputs written: {len(glob.glob(S + '/out/*/*.new-*.txt'))} files (.txt) under out/")
cnt = collections.Counter(); byc = collections.defaultdict(list); un = []
for n in names:
    c, why = classify.classify(n)
    if c is None: un.append(n)
    else: cnt[(c, why)] += 1; byc[(c, why)].append(n)
P(""); P("| class | files | reason |"); P("|---|---|---|")
for (c, why), k in sorted(cnt.items()): P(f"| {c} | {k} | {why} |")
P(""); P("Differences matching no rule (UNEXPLAINED unless SUMMARY-head.md says otherwise):"); P("")
for n in un: P(f"- {n}")
P(""); P("Files of the intended and side-effect classes:"); P("")
for (c, why), fs in sorted(byc.items()):
    if c.startswith(("intended", "better", "new-program")): P(f"- {c}: " + ", ".join(sorted(set(re.sub(r'\.(base|new)-\d+\.(txt|stderr)$', '', f) for f in fs))))
nc = sh("python3 noisecheck.py").strip()
P(""); P("Files classified noise whose changed lines still differ after all numbers and hex ids are stripped (noisecheck.py), checked by hand in SUMMARY-head.md:"); P(""); P("```"); P(nc or "(none)"); P("```")

# ---- reruns
P(""); P("## Step 1 follow-ups: reruns of items the main pass left open")
P("| run | build | JDK | exit | result |"); P("|---|---|---|---|---|")
def exitline(t):
    m = re.search(r"^# exit (\d+)", t, re.M); return m.group(1) if m else "?"
for f in sorted(glob.glob(S + "/out/rerun/*.txt")):
    b = os.path.basename(f); m = re.match(r"(.*)\.(base|new)-(\d+)\.txt", b)
    if not m: continue
    t = rd(f)
    if b.startswith("VectorMissing"):
        r = re.findall(r"records whose own vector does not bring them back in the top 10: (\d+)", t)
        mm = re.search(r"before close: records (\d+)", t)
        res = f"records {mm.group(1) if mm else '-'}, own-vector misses {r}"
    elif b.startswith("RidLookupScaling"): res = f"{len(re.findall('RESULT lookupByRID', t))} lookupByRID lines"
    elif b.startswith("VectorDiff"): res = ("SEVER line" if re.search(r"SEVER", rd(f[:-4] + '.stderr')) else "no SEVER line") + "; " + "; ".join(re.findall(r"recall@10 ([\d.]+)", t)[-1:])
    elif b.startswith("IndexVsScanDiff"): res = (re.search(r"SUMMARY queries (\d+) mismatches (\d+)", t) or re.match("", "")) and re.search(r"SUMMARY queries (\d+) mismatches (\d+)", t).group(0) or "no SUMMARY"
    elif b.startswith("TsFresh"): res = (re.findall(r"BAD \d+ of \d+", t) or ["no BAD line"])[-1]
    else: res = ""
    P(f"| {m.group(1)} | {'O' if m.group(2)=='base' else 'N'} | {m.group(3)} | {exitline(t)} | {res} |")

# ---- step 3
P(""); P("## Step 3: targeted checks")
P("### Existing targeted programs of the previous sweep (CypherAbsenceDiff, LiteralShapeDiff), summary lines")
P("| program | build | JDK | summary line |"); P("|---|---|---|---|")
for f in sorted(glob.glob(S + "/out/targeted/*.txt")):
    b = os.path.basename(f); m = re.match(r"(.*)\.(base|new)-(\d+)\.txt", b)
    last = [l for l in open(f, errors="replace") if l.startswith("SUMMARY")]
    P(f"| {m.group(1)} | {'O' if m.group(2)=='base' else 'N'} | {m.group(3)} | {last[-1].strip() if last else 'NO SUMMARY'} |")
P(""); P(sh("python3 targeted_summary.py"))
P(""); P("### TsFresh9721 (list-h): the fresh-hunt oracle with the LONG nulls written as 0 (the oracle's own model), BAD n of m")
P("| configuration | O | N |"); P("|---|---|---|")
cfgs = collections.OrderedDict()
for f in sorted(glob.glob(S + "/out/ts-fresh-9721/*.txt") + glob.glob(S + "/out/rerun/TsFresh9721*.txt")):
    b = os.path.basename(f); m = re.match(r"TsFresh9721(?:\.(\w+))?\.(base|new)-(\d+)\.txt", b)
    if not m: continue
    t = rd(f); found = re.findall(r"BAD \d+ of \d+", t); bad = found[-1] if found else f"exit {exitline(t)}, no BAD line (container memory cap)"
    cell = cfgs.setdefault(m.group(1) or "default", {}); k = "O" if m.group(2) == "base" else "N"
    if found or k not in cell: cell[k] = bad
for k, v in cfgs.items(): P(f"| {k} | {v.get('O','-')} | {v.get('N','-')} |")
P(""); P("### Time series upgrade check (TsUpgrade): a database written by O, opened by O and by N")
for j in (25, 21):
    a, b = S + f"/out/ts-upgrade/TsUpgrade.verify.base-{j}.txt", S + f"/out/ts-upgrade/TsUpgrade.verify.new-{j}.txt"
    if not (os.path.exists(a) and os.path.exists(b)): continue
    la = [l for l in rd(a).splitlines() if l.startswith("Q ")]; lb = [l for l in rd(b).splitlines() if l.startswith("Q ")]
    ph = collections.OrderedDict()
    for x, y in zip(la, lb):
        k = x.split("|")[0]; ph.setdefault(k, [0, 0]); ph[k][0] += 1; ph[k][1] += (x != y)
    P(f"- JDK {j}: exit O {exitline(rd(a))}, N {exitline(rd(b))}; query lines that differ O against N per phase: " + "; ".join(f"{k.strip()[2:]} {v[1]} of {v[0]}" for k, v in ph.items()))
    for x, y in zip(la, lb):
        if x != y and "reopened-as-found" in x: P(f"  - differing: `{re.sub(r'^Q [^|]*[|] ', '', x.split(' -> ')[0])[:90]}`")
P(""); P("### JsonNested: Result.toJSON() of nodes, edges and paths in maps and lists (lines that differ O against N)")
for j in (25, 21):
    a, b = S + f"/out/targeted-i/JsonNested.base-{j}.txt", S + f"/out/targeted-i/JsonNested.new-{j}.txt"
    if not (os.path.exists(a) and os.path.exists(b)): continue
    la = [l for l in rd(a).splitlines() if not l.startswith("#")]; lb = [l for l in rd(b).splitlines() if not l.startswith("#")]
    P(f"- JDK {j}: {sum(x != y for x, y in zip(la, lb))} of {len(la)} lines differ")
    for x, y in zip(la, lb):
        if x != y: P(f"  - O `{x.split(' -> ')[-1][:150]}`  N `{y.split(' -> ')[-1][:150]}`")

# ---- fresh hunt
P(""); P("## Fresh-code hunt programs rerun on N (out/fresh-hunt; O = the previous sweep's outputs of a77e4fef37)")
P("| program | build | JDK | result line |"); P("|---|---|---|---|")
def fresh_lines(base, tag):
    for f in sorted(glob.glob(base + "/*.new-*.txt")):
        b = os.path.basename(f); m = re.match(r"(.*)\.(new)-(\d+)\.txt", b)
        L = rd(f).splitlines()
        key = [l for l in L if re.match(r"^(BAD \d+ of|SUMMARY BAD|queries |final count)", l)]
        if m.group(1).startswith("Bg2Pow53"): key = [f"{sum(l.startswith('DIFF') for l in L)} of {sum(l.startswith(('DIFF','same')) for l in L)} statements differ from the document twin"]
        if m.group(1).startswith(("ReopenDin", "GroupByCce")): key = [f"{sum(l.lower().startswith('ok') for l in L)} ok lines, {sum(l.startswith(('BAD','FAIL','DIFF')) for l in L)} bad"]
        P(f"| {m.group(1)} | {tag} | {m.group(3)} | {(key[-1] if key else '?')[:170]} |")
fresh_lines(S + "/../regression-sweep-a77e4fef37-20261011/out/fresh-hunt", "O")
fresh_lines(S + "/out/fresh-hunt", "N")
P(""); P("kill -9 harnesses (out/crash-hunt; GavCrash write/kill/verify per update mode and edge flavor, TsCrash), JDK 25: verify stdout 'BAD n' counts")
P("| run | O | N |"); P("|---|---|---|")
runs = sorted({re.sub(r"-(new|ref)$", "", os.path.basename(f)[:-4]) for f in glob.glob(S + "/out/crash-hunt/*-v*.txt")})
def badline(p):
    if not os.path.exists(p): return "-"
    t = rd(p); m = re.findall(r"^BAD (\d+)", t, re.M)
    if os.path.exists(p[:-4] + ".stderr") and "OutOfMemoryError" in rd(p[:-4] + ".stderr"): return "OOM in verify"
    return f"BAD {m[-1]}" if m else "no BAD line"
for r in runs: P(f"| {r} | {badline(S+'/out/crash-hunt/'+r+'-ref.txt')} | {badline(S+'/out/crash-hunt/'+r+'-new.txt')} |")
P(""); P("## CrashLifecycle (kill -9, 4 rounds, JDK 25): N verify lines")
for f in sorted(glob.glob(S + "/out/crash-recovery/*.new-25.txt")):
    t = [l for l in open(f, errors="replace") if l.startswith("RESULT")]
    P(f"- {os.path.basename(f)}: " + "; ".join(re.sub(r'\s+', ' ', x.strip())[:110] for x in t[:2]))

# ---- timing
P(""); P("## Step 2: interleaved A/B timing (A = O a77e4fef37, B = N 6d7e4400a3; names ending -v8910: A = 89100cb279; tools/ab.py, round 0 dropped, --noise ~/build-scratch/laptop_noise.jsonl)")
P(sh("python3 ab_summary.py"))
ex = sh("SWEEP_OUT=out-extra python3 -I compare_sweep.py"); open(S + "/compare-extra-raw.txt", "w").write(ex)
P(""); P("### Probes (out-extra): " + re.search(r"^TOTAL (.*)$", ex, re.M).group(1))
open(S + "/SUMMARY-generated.md", "w").write("\n".join(out))
import summary_head
open(S + "/SUMMARY.md", "w").write(summary_head.head() + "\n" + "\n".join(out) + "\n")
print(open(S + "/SUMMARY.md").read()[:6000])
