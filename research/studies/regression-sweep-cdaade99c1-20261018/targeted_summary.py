#!/usr/bin/env python3
"""targeted_summary.py: tables for out/targeted-g (list-g) read from the raw outputs; every figure is parsed from the RESULT lines, none typed."""
import glob, os, re, collections
S = os.path.dirname(os.path.abspath(__file__)); D = S + "/out/targeted-g"
def lines(p): return [l.rstrip("\n") for l in open(p, errors="replace")]
def files(prog, arm, jdk): return sorted(glob.glob(f"{D}/{prog}.*.{arm}-{jdk}.txt"))
def num(rx, l): m = re.search(rx, l); return int(m.group(1)) if m else None
print("### GroupedNeighborsChurn (#9790 with #9633): grouped vector.neighbors / vector.sparseNeighbors, k=5 groups x 3, concurrent writer; SHORT = fewer than 15 rows")
print("hot = the writer deletes the 30 nearest records of a hot query per commit plus 30 random; uniform = random deletes only (-Dhotdel=0). Pooled over the runs of the variant.")
print()
print("| variant | JDK | build | runs | dense probes | dense short | dense short ppm | ungrouped control probes | control short | sparse probes | sparse short | sparse short ppm | quiet short (dense+sparse) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for var, pat in (("hot", "r"), ("uniform", "u")):
    for jdk in (25, 21):
        for arm in ("base", "new"):
            fs = [f for f in files("GroupedNeighborsChurn", arm, jdk) if re.search(rf"\.{pat}\d\.", f)]
            dp = ds = cp = cs = sp = ss = qs = 0
            for f in fs:
                for l in lines(f):
                    if l.startswith("RESULT dense-churn probes"):
                        dp += num(r"probes (\d+)", l); ds += num(r"short (\d+) exceptions", l)
                        cp += num(r"control probes (\d+)", l) or 0; cs += num(r"control probes \d+ short (\d+)", l) or 0
                    if l.startswith("RESULT sparse-churn probes"): sp += num(r"probes (\d+)", l); ss += num(r"short (\d+) exceptions", l)
                    if re.match(r"RESULT (dense|sparse)-quiet", l): qs += num(r"short (\d+)", l)
            if not fs: continue
            print(f"| {var} | {jdk} | {'O' if arm=='base' else 'N'} | {len(fs)} | {dp} | {ds} | {ds*1000000//max(dp,1)} | {cp} | {cs} | {sp} | {ss} | {ss*1000000//max(sp,1)} | {qs} |")
print()
print("### IndexVsScanDiff (#9742 #9695 #9794 #9811): the same 3000 rows in an indexed type A (LSM_TREE), H (HASH) and B (no index), 86 SQL / Cypher queries; MISMATCH = an indexed type answers differently from the scan")
print()
print("| JDK | build | run | queries | mismatches | lookupByKey under DDL: lookups | empty answers without exception | threw | other RESULT lines that differ from the O run |")
print("|---|---|---|---|---|---|---|---|---|")
def scanrows(f): return {l.split(" rows ")[0]: l for l in lines(f) if l.startswith("RESULT ") and " rows " in l and "SUMMARY" not in l}
for jdk in (25, 21):
    ref = {}
    for arm in ("base", "new"):
        for f in files("IndexVsScanDiff", arm, jdk):
            L = lines(f); sm = [l for l in L if "SUMMARY" in l]; lk = [l for l in L if "lookupByKey" in l]
            q = num(r"queries (\d+)", sm[0]) if sm else None; mm = num(r"mismatches (\d+)", sm[0]) if sm else None
            rows = scanrows(f)
            if arm == "base" and not ref: ref = rows
            diff = "-" if arm == "base" else str(sum(1 for k, v in rows.items() if re.sub(r"\| .*", "", ref.get(k, "")).strip() != re.sub(r"\| .*", "", v).strip()))
            print(f"| {jdk} | {'O' if arm=='base' else 'N'} | {os.path.basename(f).split('.')[1]} | {q} | {mm} | {num(r'lookups (\d+)', lk[0]) if lk else None} | {num(r'MISSING-without-exception (\d+)', lk[0]) if lk else None} | {num(r'threw (\d+)', lk[0]) if lk else None} | {diff} |")
print()
print("### BucketInsertRace (#9694): 8 threads x 300 transactions into one bucket (One), two buckets (Two), db.async() (AsyncOne); lost / corrupt / duplicate are against the committed set, also after close and reopen")
print()
print("| JDK | build | run | phase | committed | lost | corrupt | duplicate | commit conflicts | pages | payload bytes per page |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for jdk in (25, 21):
    for arm in ("base", "new"):
        for f in files("BucketInsertRace", arm, jdk):
            for l in lines(f):
                m = re.match(r"RESULT (One|Two) sync (live|reopened): committed (\d+) .* lost (\d+) corrupt (\d+) duplicate (\d+) extra \d+(?: conflicts (\d+))?.* pages (\d+) bytes-per-page (\d+)", l)
                if m: print(f"| {jdk} | {'O' if arm=='base' else 'N'} | {os.path.basename(f).split('.')[1]} | {m.group(1)} {m.group(2)} | {m.group(3)} | {m.group(4)} | {m.group(5)} | {m.group(6)} | {m.group(7) or '-'} | {m.group(8)} | {m.group(9)} |")
                m = re.match(r"RESULT AsyncOne async: submitted (\d+) callbacks (\d+) present (\d+) missing-vs-callbacks (\d+) corrupt (\d+) duplicate (\d+) errors (\d+) .* pages (\d+)", l)
                if m: print(f"| {jdk} | {'O' if arm=='base' else 'N'} | {os.path.basename(f).split('.')[1]} | async | {m.group(3)} of {m.group(1)} | {m.group(4)} | {m.group(5)} | {m.group(6)} | errors {m.group(7)} | {m.group(8)} | - |")
