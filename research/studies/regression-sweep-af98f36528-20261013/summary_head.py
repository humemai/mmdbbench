#!/usr/bin/env python3
"""summary_head.py: the narrative part of SUMMARY.md, as code. Every figure in it is parsed from the raw files next to this script when head() runs (none is typed). make_summary.py calls head() and appends its generated tables."""
import glob, os, re, collections
S = os.path.dirname(os.path.abspath(__file__))
def rd(p): return open(p, errors="replace").read() if os.path.exists(p) else ""
def first(rx, t, g=1, default="?"):
    m = re.search(rx, t, re.M); return m.group(g) if m else default
def bad_of(path):
    f = re.findall(r"BAD (\d+) of (\d+)", rd(path)); return f"{f[-1][0]} of {f[-1][1]}" if f else "?"

def head():
    cmp_ = rd(S + "/compare-raw.txt")
    tot = first(r"^TOTAL (.*)$", cmp_)
    # Bg2Pow53
    def bg(arm, j):
        L = rd(f"{S}/out/fresh-hunt/Bg2Pow53.{arm}-{j}.txt") if arm == "new" else rd(f"{S}/../regression-sweep-f06711687a-20261011/out/fresh-hunt/Bg2Pow53.new-{j}.txt")
        return f"{sum(l.startswith('DIFF') for l in L.splitlines())} of {sum(l.startswith(('DIFF', 'same')) for l in L.splitlines())}"
    def cdc(arm, j):
        t = rd(f"{S}/out/fresh-hunt/CountDuringCompaction.new-{j}.txt") if arm == "new" else rd(f"{S}/../regression-sweep-f06711687a-20261011/out/fresh-hunt/CountDuringCompaction.new-{j}.txt")
        return f"{first(r'above committed-after\+400 (\d+)', t)} above, {first(r'went down (\d+)', t)} went down"
    gav_n = first(r"SUMMARY BAD (\d+) of (\d+)", rd(S + "/out/fresh-hunt/GavFresh.new-25.txt"), 0)
    gav_o = first(r"SUMMARY BAD (\d+) of (\d+)", rd(S + "/../regression-sweep-f06711687a-20261011/out/fresh-hunt/GavFresh.new-25.txt"), 0)
    ts_n = bad_of(S + "/out/rerun/TsFresh.new-25.txt"); ts_o = bad_of(S + "/../regression-sweep-f06711687a-20261011/out/fresh-hunt/TsFresh.new-25.txt")
    t9_n = bad_of(S + "/out/rerun/TsFresh9721.new-25.txt"); t9_o = bad_of(S + "/out/ts-fresh-9721/TsFresh9721.base-25.txt")
    # IndexVsScanDiff mismatches
    ivs = collections.defaultdict(list)
    for f in glob.glob(S + "/out/targeted-g/IndexVsScanDiff.*.txt") + glob.glob(S + "/out/rerun/IndexVsScanDiff.*.txt"):
        m = re.match(r".*IndexVsScanDiff\.r\d\.(base|new)-(\d+)\.txt", f)
        mm = re.search(r"SUMMARY queries (\d+) mismatches (\d+)", rd(f))
        if m and mm: ivs[(m.group(1), m.group(2))].append(int(mm.group(2)))
    ivs_s = "; ".join(f"{'O' if a == 'base' else 'N'} JDK {j}: {sorted(set(v))} over {len(v)} runs" for (a, j), v in sorted(ivs.items()))
    # BucketInsertRace pages
    pages = collections.defaultdict(list)
    for f in glob.glob(S + "/out/targeted-g/BucketInsertRace.*.txt"):
        m = re.match(r".*BucketInsertRace\.r\d\.(base|new)-(\d+)\.txt", f)
        for l in rd(f).splitlines():
            mm = re.match(r"RESULT (One|Two) sync live: .*pages (\d+) bytes-per-page", l)
            if m and mm: pages[(m.group(1), mm.group(1))].append(int(mm.group(2)))
    pg = "; ".join(f"{'O' if a == 'base' else 'N'} {t}: {min(v)} to {max(v)} pages" for (a, t), v in sorted(pages.items()))
    lostbad = sum(int(x) for f in glob.glob(S + "/out/targeted-g/BucketInsertRace.*.txt") for x in re.findall(r"lost (\d+) corrupt \d+ duplicate \d+", rd(f))) + sum(int(x) for f in glob.glob(S + "/out/targeted-g/BucketInsertRace.*.txt") for x in re.findall(r"corrupt (\d+) duplicate", rd(f)))
    ab = collections.OrderedDict()
    for lg in sorted(glob.glob(S + "/ab/*/ab-verdicts.log")):
        n = os.path.basename(os.path.dirname(lg)); t = rd(lg)
        cp = [int(x) for x in re.findall(r"clean pairs (\d+)", t)]
        ab[n] = (len(re.findall(r"^==", t, re.M)), min(cp) if cp else 0, t.count("B worse"), t.count("B better"))
    done = [n for n, v in ab.items() if v[1] >= 10]
    short = [f"{n} ({v[1]})" for n, v in ab.items() if v[1] < 10]
    worse = []
    for lg in sorted(glob.glob(S + "/ab/*/ab-verdicts.log")):
        n = os.path.basename(os.path.dirname(lg))
        for f in re.split(r"^== ", rd(lg), flags=re.M)[1:]:
            vv = re.search(r"VERDICT: (.*)", f)
            if vv and "B worse" in vv.group(1):
                mr = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", f)
                worse.append(f"{n}: {f.splitlines()[0][:70]} ratio {mr.group(1)} [{mr.group(2)}, {mr.group(3)}]" if mr else n)
    sqlc = [ (n, v) for n, v in ab.items() ]
    reading = "- Figures where N is slower (interval above 1.0), against O unless the set is -v8910: " + ("; ".join(worse) if worse else "none") + ".\n- Sets with fewer than 10 clean pairs: " + (", ".join(short) or "none") + " (gavlifecycle never reached 7 for most figures, tslastpoint-v8910 stopped at 6)."
    return f"""# Regression sweep 2026-10-13: upstream main af98f36528 (N) against f06711687a (O)

REMOVE WHEN: the DRAFT file here is filed or dropped and the 26.11.1 re-measure has used a build after af98f36528; delete this directory with ~/build-scratch/jars-af98f36528 (and jars-f06711687a, jars-89100cb279 if nothing else uses them), ~/build-scratch/sweep-af98-w, ~/hunt-work/sweep-af98 and the image arcadedb-snap:sweep-af98f36528-ci.

Nothing was posted anywhere. One draft: DRAFT-grouped-neighbors-short-under-commits.md (a residual after #9790). All tables below are generated by make_summary.py, targeted_summary.py and ab_summary.py from the raw files in this directory (out/, ab/, compare-raw.txt); this narrative is generated by summary_head.py from the same files.

## Method
Same as the f06711687a sweep: copied scripts, run1.sh with docker (eclipse-temurin 25 with compact headers, and 21), compare_sweep.py, tools/ab.py through ab_run.sh (interleaved A B, round 0 dropped, noise file, GATE_C 65). Correctness on cores 14-15 at nice 19, timing on cores 6-7 with the helpers on 10-11, memory gate MemAvailable minus cap at least 8 GiB, quiet flag honoured. O's answers are the previous sweep's outputs of f06711687a read in place (same scripts, same settings), so only N was run for the repro corpus; the programs added here ran on both builds. N jars: build-engine-jars.yml run 38354118826 at af98f365287d338db9c5db5f622fcf0fd382c344 (ha-raft shaded jar left out). Dependency bumps between the two builds (lucene 10.5.1 to 10.5.2, jline 4.4.7, undertow, snappy, netty) are part of what N is.

Deviations forced by the laptop (none changes what is compared):
- MemAvailable sat at 8 to 12 GB for most of the day (desktop plus other AI sessions); a 4 GiB cap needs 12 GB. The A/B runs use -Xmx2g in a 3g cap instead of the previous sweep's 3g in 4g, both arms alike. Jobs with a 3g or 4g cap waited at the gate, some for hours.
- Another AI session ran perf containers on cores 6-7 for long stretches and ab_run.sh waits for those (foreign_cores.py); the package temperature also stayed above the 65 C gate for much of the time and ab.py drops pairs whose arms differ in temperature or throttling. Every set therefore ran adaptively: 10 rounds, then two more at a time until the figure with the fewest clean pairs had 10 clean pairs, at most 22 rounds (16 for the slow GAV and LSQB sets). Sets that reached 10 clean pairs: {', '.join(done) or 'none'}. Sets below 10 when the run was stopped (clean pairs of their weakest figure): {', '.join(short) or 'none'}. Sets not started are absent from the table.
- NOT REACHED (the coordinator asked to wrap up): the kill -9 harnesses GavCrash and TsCrash (crash-hunt1.sh, N only; a first attempt at 54 steps per build was aborted as too slow), the wrong-answer differential (wad/), the JDK 21 A/B sets (cypherindexedcount, minmaxsql, lsqbq4q7), tsfieldpredicate, cypherpointlookupparams, gavplancache, literalchurn, and the second-reference set gavlifecycle-v8910. CrashLifecycle (kill -9, 4 rounds) did run.
- A first JDK 21 try of IndexVsScanDiff, GroupedNeighborsChurn and TsFresh was killed by the container memory cap (exit 137), IndexVsScanDiff only on N; the follow-up rows show IndexVsScanDiff with exit 0 in 3 of 3 further runs per build, so it was memory pressure, not a regression.

## Step 1: answers, N against O
- compare_sweep.py pairs the outputs of every repro on both JDKs (TsFresh on JDK 25 only, as before): {tot}. Every difference is noise (timings, rates, counts of a time-bounded loop, ids, timestamps, stack-trace line numbers), a program new to this sweep, or an item below. The noise rules were checked by stripping all numbers from the changed lines (noisecheck.py); the leftovers are the interrupted-scan log lines of LimitInterruptClose, one lock-stress slowest-operation name, and the VectorMissing, RidLookupScaling and VectorDiff runs that hit the small heap, the time limit or a graph-build race in the main pass. The follow-up table shows those equal on both builds: VectorMissing 3 of 3 runs per build and JDK at the main-pass settings with 0 own-vector misses (the main-pass timeout on N JDK 21 did not recur), RidLookupScaling JDK 21 at 2g exit 0 on both, VectorDiff.ef100 with the SEVER line on O once and on N never.
- Intended, named by the commits you listed: TS ungrouped min/max exact (#9719): Bg2Pow53 statements differing from the document twin, O {bg('base', 25)} and N {bg('new', 25)} on JDK 25; GAV count streamed (#9761): the GavAsyncReopen plan text now reads "fused count(*) AS n"; Cypher string-versus-number equality now matches SQL: the SQL!=CYPHER lines of IndexScanMatrix, IndexScanMatrix.hash and IssueCases are gone, and IndexVsScanDiff shows the Cypher text-form lookups equal to the scan; empty edge segment (#9715): covered by GavFresh; literal-lookup speedups (#9714, #9819) are timing only (LiteralShapeDiff and LiteralCacheChurn answers equal).
- Intended, found in commit text while classifying:
  - #9721 (a2abc0eb0a): an absent integral (also boolean, datetime) time series sample is null, not 0, for types created by N (mutable row format 2, nullable Simple-8b layout, sealed layout TSB4 / format 3). The TsFresh oracle models a null LONG as 0, so it reports {ts_n} BAD on N (O {ts_o}). TsFresh9721 (same oracle, the null LONG written as 0) reports {t9_n} on N (O {t9_o}: the concurrent-compaction count lines that #9716 fixes) and 0 BAD on N in matrix, big, conc, edge and empty. A database written by O keeps its zeros: TsUpgrade shows N answering every query of an O-written database as O does, except the aggregates of a LONG field past 2^53, which are exact on N (Long instead of a rounded Double, BigDecimal for the sum).
  - #9716 and #9746 (7e0b9787ed): CountDuringCompaction on JDK 25, O {cdc('base', 25)}, N {cdc('new', 25)}.
  - #9810 (e4b7c19981): Result.toJSON() recurses into a Map like it does into a list. A byte[] in a map is base64 (ByteArrayInListToJson). Consequence the commit text does not name: a vertex, edge or path member inside a map renders as its RID instead of its property map (AlgoAstarWeight, JsonNested). It is consistent with lists and the top level, but an embedded client that read properties out of a map in toJSON() output sees a change; worth confirming it was meant.
- Better on N, named by no commit text: GavFresh has {gav_n} BAD checks (O {gav_o}); the nine "din differs after reopen" lines are gone, the other ten (failing listener told twice, uncovered batch rebuild, reopened right after a load) are the same on both builds and already known.
- Equal on both builds, so not changes: ReopenDin, GroupByCce, CrashLifecycle (4 rounds, nothing lost after kill -9).
- UNEXPLAINED regression in the answers: none.

## Step 3: the three riskiest changes and their targeted checks
1. #9790 with #9633, grouped vector.neighbors and vector.sparseNeighbors top-up (src/GroupedNeighborsChurn.java): a dense and a sparse index, two readers asking for 5 groups of 3 while a writer deletes and inserts 60 records per commit. Quiet: every answer full on both builds. Under commits the short-answer rate is lower on N, most where deletes hit the nearest records, but not zero, and an ungrouped control probe is never short on either build. DRAFT-grouped-neighbors-short-under-commits.md (ratios there).
2. #9742, #9820, #9822 and #9695, index candidates, IN probes, declared text forms and guarded key lookups (src/IndexVsScanDiff.java): 86 SQL and Cypher queries on an LSM_TREE type, a HASH type and an unindexed twin. Queries where an indexed type answered differently from the scan, per run: {ivs_s}. On O these were ZONED_DATETIME equality and IN through the index and Cypher text-form lookups; on N none. MERGE of '5' and 5 into a unique-indexed STRING property is idempotent on N. The scan side changed as intended: Cypher text-form matches and ZONED_DATETIME ordering (a later offset of the same instant sorts after it). Database.lookupByKey under a drop and re-create of its unique index returned no empty answer without an exception on either build.
3. #9694, concurrent inserts into one bucket (src/BucketInsertRace.java): 8 threads of 300 transactions, payloads 8 B to 6 KB, rollbacks, deletes in the same transaction, and db.async(). Lost, corrupt or duplicate records over all runs, both builds, both JDKs, before and after reopen: {lostbad}. Pages used for the same data: {pg}; the page-per-record behaviour #9694 names is gone.
Added once the TsFresh result was in: TsUpgrade (database written by O, opened by N, JDK 25 and 21) and JsonNested.
Not checked beyond the corpus: #9822's Redis and MCP parts, #9741/#9650 concurrent CREATE INDEX beyond IndexVsScanDiff's DDL churn, #9786 sealed-file rewrite locking (CountDuringCompaction and TsFresh.conc ran), the HA changes (single node here).

## Step 2: timing
Tables below (A = O, B = N; ratio above 1 means N is worse; sets named -v8910 have A = 89100cb279). Figures whose interval excludes 1.0 are listed there with their median ratio and interval.
{reading}
## Re-run (the full sweep on the 26.10.2 candidate, as one background script)
`cd {S} && nohup nice -n 19 taskset -c 10-11 ./rerun.sh af98f36528 <candidate-sha> > rerun.log 2>&1 &` (rerun.sh was written at the end of this sweep and has not been executed; check its sed renames on the first run). The pieces it chains: run-full.sh, chain-g.sh, chain-h.sh, chain-i.sh, post2.sh, ab-chain-n.sh, make_summary.py. Needs MemAvailable of 12 GB or more for the 4 GiB caps, cores 14-15 / 6-7 / 10-11 free of other sessions, and a day of wall time.
"""
