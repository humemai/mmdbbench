#!/usr/bin/env python
# tiervec-three-way-gen-20261108.py: writes research/tiervec-three-way-SECTION-<date>.md, the registration section for the tiervec three-way comparison, phase 1.
# Every figure of the section is computed here (from the existing result rows through own-vector-three-way-20261108.py:state_numbers(), from the DRAFT, sysfs and /proc/cpuinfo) and every
# literal quoted from a text file is asserted against the file; the thresholds are the scorer's constants. Run: uv run --no-project python -I research/tiervec-three-way-gen-20261108.py
import importlib.util, re, subprocess

B = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench'
spec = importlib.util.spec_from_file_location('scorer', B + '/research/own-vector-three-way-20261108.py')
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

STAMP = subprocess.check_output(['date', '+%Y%m%d'], text=True).strip()
NOW = subprocess.check_output(['date', '+%Y-%m-%d %H:%M KST'], text=True).strip()
OUT = f'{B}/research/tiervec-three-way-SECTION-{STAMP}.md'
assert OUT == S.SECTION, (OUT, S.SECTION)

N = S.state_numbers()
CV, MIX = N['_CV'], N['_mix']
DRAFT = open(S.DRAFT).read()
assert 'DRAFT' in DRAFT.splitlines()[0]

# ---------------------------------------------------------------- run-time estimate from existing rows (the draft's formula, split by run kind)
OVER, WAIT, LOOP = 20.0, 6.0, 3.0   # s per JVM: start, data and ground-truth read; typical wait-for-quiet (two 3 s windows, ASSUMPTION); the 500-turn loop
SRC = {'T1': 'T1-200', 'T2s': 'T2s-200', 'T1t': 'T1t-200'}


def sweep_s(ds, a):
    cv = CV[(ds, a)]
    return sum(4 * 1000 * x['p50_us'] / 1e6 for x in cv) * (6.0 / len(cv))


def mixed_build(ds, ix):
    if ix == 'tier':
        rs = [r for r in MIX if r['dataset'] == ds and r['index'] == 'tier' and r['n'] == 100000 and r['ctor'] == 'maxSegments=1,mergeFan=2,mergeRatePerSec=0,mergeAll=true,tailLimit=2000']
    else:
        rs = [r for r in MIX if r['dataset'] == ds and r['index'] == 'jvector' and r['n'] == 100000 and r['ctor'] == '' and r.get('turns') == 500 and 'arm' not in r]
    assert rs, (ds, ix)
    return sorted(rs, key=lambda x: x['ts'])[-1]['build_s']


EST = {}
for ds in S.DATASETS:
    per = {}
    for e in (100, 200):
        for t in S.TIERS:
            a = SRC[t]
            per[f'{t}-{e}'] = CV[(ds, a)][0]['build_s'] + sweep_s(ds, a) + OVER + WAIT + LOOP
        per[f'JV-{e}'] = CV[(ds, 'JV-100')][0]['build_s'] + sweep_s(ds, 'JV-100') + OVER + WAIT + LOOP
    for e in (100, 200):
        per[f'mixed T-{e}'] = mixed_build(ds, 'tier') + OVER + WAIT + LOOP
        per[f'mixed JV-{e}'] = mixed_build(ds, 'jvector') + OVER + WAIT + LOOP
    EST[ds] = per
N['est_rows'] = '\n'.join(f"| {ds} | " + ', '.join(f'{k} {v:.0f}' for k, v in EST[ds].items()) + f" | {sum(EST[ds].values()) / 3600:.2f} | {sum(EST[ds].values()) * 5 / 3600:.2f} |" for ds in S.DATASETS)
N['est_s'], N['est_d'] = f"{sum(EST['sift128'].values()) * 5 / 3600:.2f}", f"{sum(EST['dbpedia768'].values()) * 5 / 3600:.2f}"
N['est_tot'] = f"{sum(sum(v.values()) for v in EST.values()) * 5 / 3600:.1f}"
N['wait_worst'] = f"{12 * 5 * 120 / 3600:.1f}"
for line in ('| sift128 | T1-100 69, T1-200 69, T2s-200 69, T1t-200 70, JV-100 84, JV-200 84, AD-100 236 | 0.62 | 0.95 |', '| dbpedia768 | T1-100 165, T1-200 165, T2s-200 175, T1t-200 165, JV-100 191, JV-200 191, AD-100 431 | 1.46 | 2.06 |'):
    assert line in DRAFT, line
N['draft_rows'] = '\n'.join(['| sift128 | T1-100 69, T1-200 69, T2s-200 69, T1t-200 70, JV-100 84, JV-200 84 | 0.62 |', '| dbpedia768 | T1-100 165, T1-200 165, T2s-200 175, T1t-200 165, JV-100 191, JV-200 191 | 1.46 |'])

# ---------------------------------------------------------------- machine facts and the source-set difference
cpuinfo = open('/proc/cpuinfo').read()
flags = cpuinfo.split('flags')[1].split('\n')[0].split()
N['avx2'] = 'yes' if 'avx2' in flags else 'no'
N['avx512'] = 'yes' if any(x.startswith('avx512') for x in flags) else 'no'
N['model'] = re.search(r'model name\s*:\s*(.*)', cpuinfo).group(1)
assert N['avx2'] == 'yes' and N['avx512'] == 'no'


def sysf(p):
    try:
        return open(p).read().strip()
    except OSError:
        return '?'


N['f8'], N['sib8'] = sysf('/sys/devices/system/cpu/cpu8/cpufreq/cpuinfo_max_freq'), sysf('/sys/devices/system/cpu/cpu8/topology/thread_siblings_list')
T = 'com/humemai/vec/'
diffs = {}
for src, dst in (('tier/main/TieredIndex.java', 'TieredIndex.java'), ('flat/main/Kernels.java', 'Kernels.java')):
    new = subprocess.check_output(['git', '-C', '$REPOS/humemai/tiervec', 'show', f'origin/main:src/main/java/{T}{dst}'], text=True)
    out = subprocess.run(['diff', S.OV + '/src/' + src, '-'], input=new, capture_output=True, text=True).stdout
    diffs[dst] = sum(1 for ln in out.splitlines() if ln[:1] in '<>')
N['diff_tier'], N['diff_kernels'] = diffs['TieredIndex.java'], diffs['Kernels.java']
N['tv_sha'] = subprocess.check_output(['git', '-C', '$REPOS/humemai/tiervec', 'rev-parse', 'origin/main'], text=True).strip()
N['tv_log'] = subprocess.check_output(['git', '-C', '$REPOS/humemai/tiervec', 'log', '-1', '--format=%h %ad %s', '--date=short', 'origin/main'], text=True).strip()
N['curve_table'] = '\n'.join(N['curve_rows'])
N['ratio_table'] = '\n'.join(N['ratio_rows'])
N['mixed_table'] = '\n'.join(N['mixed_rows'])
N['NOW'], N['STAMP'] = NOW, STAMP
N['AHEAD'], N['BEHIND'], N['CLAIM'] = f'{S.AHEAD:.2f}', f'{S.BEHIND:.2f}', f'{S.CLAIM:.2f}'
N['BG'], N['HG'], N['IG'], N['RG'] = f'{S.BUILD_GUARD:.1f}', f'{S.HELD_GUARD:.2f}', f'{S.INS_P99_GUARD:.0f}', f'{S.RECALL_GUARD:.2f}'
N['TAG'] = S.TAG

TPL = r'''# Tiervec three-way comparison, phase 1: rules T40 to T47 (pre-registered BEFORE the run)

Written @@NOW@@ (from `date`). Source: the reviewed DRAFT `research/tiervec-three-way-DRAFT-20261108.md`, with the seven decisions of the parent session of 2026-11-08 applied. Nothing in this section has run, no row tagged `@@TAG@@` exists, and `PREREGISTRATION.md` is NOT edited by this file: the parent appends it after reading. Every figure and threshold below is computed by `research/tiervec-three-way-gen-20261108.py` from the existing rows and files (never typed), and the scorer `research/own-vector-three-way-20261108.py` implements T40 to T47 as written here (`--selftest`, `--check-wrapper`, `--crosscheck`). Files of the study: wrapper `repros/own-vector-20261107/three-way/run_three_way.sh`, test `three-way/test_three_way.sh`, scorer and generator above.

## Decisions applied (binding, from the parent session)

1. The tiervec arms run from the tiervec REPOSITORY at a pinned SHA through the pinned build (`src/harness/build-pinned.sh`, `run-pinned.sh`, `PINNED=<sha12>`), not from the harness copies. The jvector arm is `src/harness/JvectorIndex.java` (jvector 4.0.2) as in the draft, compiled into the SAME harness build, so both arms run in the same JVM harness. The SHA is `THREEWAY_SHA` or, by default, origin/main of the clone as it is when the wrapper starts (no fetch); it is recorded in `PINNED.txt`, in the log and in the `sources` column of every row (`tiervec@<40 hex>`).
2. Headline build profile E: layer 0 degree 32 and efConstruction 100, ArcadeDB's default and the setting that does not flatter tiervec (our default is 200). Profile T (efConstruction 200 at the same degree) is reported next to it and is not the headline.
3. Phase 1 only. There is NO ArcadeDB arm in this section: no `ArcadeIndex`, no real engine, no `AD-*` rows. `JV-*` is jvector standalone shaped like the engine (its parameters and lifecycle), not the engine, and every sentence that quotes a result calls it jvector, never ArcadeDB. A phase 2 with a real engine arm is a dated amendment after `ArcadeIndex` exists.
4. Untimed lane (cores 8 to 11), descriptive per DECISIONS #240: this is the screen. A timed A/B on cores 6 and 7 only follows if a 1.3x claim is to be quoted outside the notes.
5. Foreign-CPU bar: the busy share of cores 8 to 11 at most 0.05 over 3 s windows of `/proc/stat`, with the wait-for-quiet of the diag wrapper (up to 120 s before each JVM).
6. 5 fresh JVMs per arm and run kind, rep-major order (with rotation, see Protocol).
7. The existing `matched-*` suite groups' rows (`matched-jvector`, `matched-graph`) are used in no rule. Their numbers appear below only as the labelled, degree-mismatched columns `JV16-200` and `G32-100`.

## Premises checked against the files

1. Degree matching. Our layer 0 has `2 * M` neighbours (`GraphIndex.java`: `this.maxDeg0 = 2 * p.M()`) and jvector's `maxConn` is the layer 0 degree (`new GraphIndexBuilder(bsp, dim, maxConn, beamWidth, ...)`, no hierarchy). Our default `M=16` (degree 32) matches jvector `M=32` (degree 32, the ArcadeDB default `maxConnections` 32, `beamWidth` 100). `matched-jvector` builds jvector with `M=16` (degree 16) and `matched-graph` builds ours with `M=32` (degree 64): both are mismatched although the suite.sh comments call them matched. The pair of this study is tier `M=16` against jvector `M=32`, and the one remaining difference is efConstruction, which the two profiles close.
2. jvector arm. `JvectorIndex` keeps the engine's lifecycle (adds go to an exact-scanned delta, `build()` is a full rebuild) and the engine's build parameters (`M` 32, `beamWidth` 100, overflow 1.2, alpha 1.2, no hierarchy, one pool of cpus - 1 threads). Its `describe()` line goes to stderr; the wrapper saves it per run and the scorer checks it (T40).
3. No engine arm exists in the harness (decision 3).
4. Hardware: the laptop has no AVX-512 (`/proc/cpuinfo` flags: avx2 @@avx2@@, any avx512 flag @@avx512@@; model @@model@@; cores 8 to 11 max @@f8@@ kHz, `thread_siblings_list` of cpu8 is `@@sib8@@`, no SMT siblings). Every JVM arm uses the 256-bit AVX2 species.
5. Source sets. The existing rows below were measured on the harness COPIES of the tiervec sources (`src/tier`, `src/graph`, `src/flat`), which differ from the repo (`diff` line counts against origin/main `@@tv_log@@`: TieredIndex @@diff_tier@@, Kernels @@diff_kernels@@). New rows come from the repo at the pinned SHA. The state table is therefore context for the thresholds, not a baseline of any rule; the regression cell of the queue line `ownvec-pinned-build-test` (T17 cell (99750, 250) split beam at the pinned build against the harness-copy rows) is the check that the two source sets agree, and it is read before this study's result is interpreted.

## The question

Is tiervec at least as good as jvector standalone, per tier, on sift128 (n = 100000, 128 dims, L2) and dbpedia768 (n = 100000, 768 dims, cosine), fp32, k = 10? "Per tier" means the three states the tiered index is in: a sealed graph segment (T1), a split-beam layout of two segments (T2s) and a graph segment plus an exact tail (T1t). "At least as good" is defined by the rules, never by the word. Untimed lane, descriptive: a speed claim for the paper or an upstream post is a timed A/B later.

## State at registration (existing rows; n=1, one build per arm, cores 8 to 11, `cpus` 4; harness-copy sources; computed by the generator)

p50 and p99 at equal recall are linearly interpolated between the two neighbouring ef points of the arm's own sweep (the T17 arithmetic); `out` = the target is outside the arm's sweep. `T1-200`, `T2s-200`, `T1t-200` are the T17 rows of the layouts (n-m, m) = (100000, 0), split beam (98000, 2000) and 99500 plus an exact tail of 500; `G-200` is `--index graph` (the mutable graph); `JV-100` is jvector `M=32,beamWidth=100`; `JV16-200` and `G32-100` are the degree-mismatched rows of premise 1, shown and used in no rule.

| dataset | arm | recall ef50 | recall ef100 | p50 us at 0.95 | p99 us at 0.95 | p50 us at 0.99 | p99 us at 0.99 | build s | held MB | RSS MB after sweep | cpus |
|---|---|---|---|---|---|---|---|---|---|---|---|
@@curve_table@@

Ratios from the same rows (tiervec arm over the other arm; below 1 = tiervec faster at equal recall):

| dataset | recall | tiervec arm | p50 / JV-100 | p99 / JV-100 | p50 / JV16-200 (mismatched) | p50 / T1-200 (the layout cost, T17) |
|---|---|---|---|---|---|---|
@@ratio_table@@

The largest ratio of any tiervec tier over `JV-100` in p50 or p99, both datasets, both recalls: @@worst_ratio@@. Same-arm session-to-session spread: the ladder registration table of `PREREGISTRATION.md` has the `graph` arm at ef 50 with p50 @@lad_s@@ us (sift128) and @@lad_d@@ us (dbpedia768); the T17 rows of the same arm and ef have @@now_s@@ and @@now_d@@; the ratios are @@spread_s@@ and @@spread_d@@, so the same arm moves about 5 percent between two sessions on this lane.

Mixed phase rows (500 turns, 1 insert then 4 queries per turn at ef 100, base 100000, the latest row per index; the `tier` row is the natural default policy, NOT the one-segment layout, so it is a reference for the insert path only; the insert p99 of the tier across the 16 long T18 rows is @@ins_lo@@ to @@ins_hi@@ us):

| dataset | index | q p50 us | q p99 us | insert p50 us | insert p99 us | fresh hit rate | row time |
|---|---|---|---|---|---|---|---|
@@mixed_table@@

## Arms and protocol

Profile E (headline): layer 0 degree 32 (tier `M=16`, jvector `M=32`), efConstruction 100. Profile T: efConstruction 200 at the same degree. Common arguments: `--dataset D --n 100000 --nq 1000 --mmap 0`, `XMX=4g`, `MEMMAX=6G`. TB = `M=16,buildThreads=3,tailLimit=1000000000,tailAgeMs=0,maxSegments=1000000,mergeRatePerSec=0` (the worker never seals or merges, so the layout is what the knobs say; `M` and `buildThreads` are written out so that the row's `ctor` proves them). MB = `M=16,buildThreads=3,maxSegments=1,mergeFan=2,mergeRatePerSec=0,mergeAll=true,tailLimit=2000` (the cap 1 baseline of T18: the base is merged into one segment before the first query, and 500 inserts stay inside the 2000-row tail). The table is exactly the block between `ARM-TABLE-BEGIN` and `ARM-TABLE-END` of the wrapper; the scorer's `--check-wrapper` compares it line by line.

| run | what | build knobs |
|---|---|---|
| recall `T1-100`, `T1-200` | tiervec, one sealed segment (100000, 0) | TB, efConstruction 100 or 200, `sealEvery=100000` |
| recall `T2s-100`, `T2s-200` | tiervec, split beam (98000, 2000) | TB, efConstruction 100 or 200, `sealEvery=98000,splitBeam=true` |
| recall `T1t-100`, `T1t-200` | tiervec, one segment 99500 plus exact tail 500 | TB, efConstruction 100 or 200, `sealEvery=99500,noFinalSeal=true` |
| recall `JV-100`, `JV-200` | jvector 4.0.2 standalone (the engine's parameters and lifecycle, emulated) | `M=32,beamWidth=100` or 200, `threads=3`, `workDir` in the study's own directory |
| mixed `T-100`, `T-200` | tiervec cap 1 plus the exact tail, insert and query loop | MB, efConstruction 100 or 200 |
| mixed `JV-100`, `JV-200` | jvector, adds into its exact delta map | as the recall arms |

Every recall run is one JVM: build, then the sweep `--sweep efSearch=10:20:50:100:200:400` on that one build (1 warm-up pass, then 3 measured passes of 1000 queries per ef), one row per ef. Every mixed run is one JVM: build, then `--turns 500 --insertsPerTurn 1 --set efSearch=100`. 5 fresh JVMs per run kind and arm (repetitions 1 to 5), each with its own build. The tier layouts at the mixed run are states of a workload, so `T2s` and `T1t` take no mixed run.

Protocol (the wrapper enforces each point, the scorer re-checks what a row can show):

- Pinned sources: `build-pinned.sh` is the only thing the wrapper builds, and only if `harness-pinned-<sha12>` does not exist yet (the directory is immutable per SHA and is reused). Batch 2 (T42) reads batch 1's SHA and ground-truth hash and refuses a different one.
- Each JVM is started under `taskset -c 8-11` with the wrapper asserting first that a process so pinned sees exactly 4 cpus; the row's `cpus` must be 4 (the diag attempt 1 lost every run to an inherited 5-cpu pin).
- Wait-for-quiet before every JVM: the busy share of cores 8 to 11 in 3 s windows of `/proc/stat` at most 0.05, for up to 120 s; the seconds waited are recorded; if it never gets quiet the run's `.foreign.txt` is written and the run is VOID. Only the time BEFORE a JVM is checked, not the run window itself (the lane discipline of CORES.md covers that).
- Order: repetition-major. The outer loop is the repetition, the inner loop runs the 12 runs of the table starting at position (rep - 1) mod 12, so the arms are interleaved in time and none always runs first. The registered statistic pairs the runs of one repetition (ratios `X rep i / Y rep i`) only for the top-up and guard words; the cell ratio is the ratio of medians.
- Per run: its own result file `<kind>-<ds>-<arm>-r<rep>.jsonl` (Bench `--results`), a GC log (`-Xlog:gc*,safepoint`), the JVM stderr (INFO and WARN lines, among them the jvector `describe()` line), the command line, the waited and foreign files. Bench has no per-query trace outside its p99 mode (which would change the measured loop), so there is none. Nothing outside `results-three-way-<ds>` and `three-way-<ds>` (and the pinned build) is written; the ground truth is read, never written, and its sha256 is recorded.
- Completeness: the wrapper exits 3 unless every arm of every run kind has 5 valid runs (right row count, `cpus` 4, tag and `sources` on every row, GC and stderr logs present, empty foreign-load file).

Held equal (the rows prove each one, see VOID): dataset files and the 1000 queries, the exact ground truth `gt/<ds>-n100000-nq1000-<metric>-k100.gt` (one file per dataset, its sha256 recorded), k 10, one query thread, the same ef values for every arm, layer 0 degree 32, heap `-Xmx4g`, cgroup 6G, G1 (the JDK 25 default), the same JDK 25, the flags `--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Djvector.enable_native_vectorization=false` (the harness `run.sh`), cores 8 to 11 with `cpus` 4 (jvector `threads` 3 and tier `buildThreads` 3).

## Figures (per JVM; the report gives the median over the valid JVMs and the min to max; percentile = `sorted[ceil(p x n) - 1]` as the harness)

- F1 recall@10 at every ef of the sweep.
- F2 p50 and p99 per query at equal recall r in {0.95, 0.99}: per JVM, interpolated over that JVM's own sweep; a target outside the sweep makes the cell `incomplete`, never a pass.
- F3 build seconds (`build_s` of the recall run, equal build threads) and, separately, of the mixed run (a second build, policy-built for the tier arm, not comparable with the one-shot seal of `T1`).
- F4 memory: `bytes_held_mb` as the index reports it, `heap_delta_mb` after a full GC, `rss_after_sweep_mb` and its `RssAnon` part.
- F5 insert latency p50 and p99, `fresh_hit_rate` and the query p50 and p99 of the loop at ef 100 (mixed run).
- F6 identity: the `sources` SHA, the jvector `describe()` line, tier `tier_segmentSizes`, `tier_tailSize`, `tier_failures`, the ground-truth hash, `cpus`.

## VOID rules (T40; a run is VOID, shown with its reason and left out of every verdict, when one fails)

`cpus` is not 4; `n`, `dataset`, `index`, `harness` tag, `nq` or `metric` is not the arm's; the `ctor` of a row is not the arm's definition (the `workDir` path aside); no `sources` column, or `sources` not `tiervec@<40 hex>`, or different from the other runs of the dataset; a recall run without all six ef points or without exactly 6 rows (a mixed run without exactly 1 row); for tier arms `tier_segmentSizes` and `tier_tailSize` not the intended layout oldest first (recall: [100000] and 0, [98000, 2000] and 0, [99500] and 500; mixed: the first segment at least 100000 and segments plus tail adding to 100500) or `tier_failures` not 0 (the T17 rule); for jvector arms the stderr `describe()` line not carrying `jvector=4.0.2`, `arm=fp32`, `M=32`, the arm's `beamWidth`, `threads=3` and the `Panama` Vector API provider; a mixed row with `fresh_hit_rate` below 1.000 (reported as a failure, never averaged) or not 500 turns; no ground-truth hash file; foreign CPU load before the JVM (`.foreign.txt` nonempty) or no wait-for-quiet record; no GC log. A run VOID for any reason is replaced only through a dated amendment (the wrapper never overwrites). Fewer than 5 valid JVMs for an arm of a decision cell: the cell is `incomplete`. A change of an arm definition after the first row is a new experiment.

## Rules (pre-registered)

Status words as T13/T21: `above` = at least 4 of 5 valid runs (80 percent with 10) above the threshold, `below` = at least that many at or below it, else `split`. Two arms differ only when the min to max ranges of their 5 values do not overlap, otherwise `inconclusive`, never a verdict. A decision cell is (dataset D, tiervec arm X of the tiers T1, T2s, T1t at a profile, recall target r in {0.95, 0.99}); its comparator Y is the jvector arm of the SAME profile (profile E: `X-100` against `JV-100`; profile T: `X-200` against `JV-200`). q(X, Y) = median p50(X) / median p50(Y) at equal recall over the valid JVMs, and q99 the same for p99.

- T40 (validity). The VOID rules above, computed first. A dataset with an `incomplete` decision cell has no verdict.
- T41 (the latency claim, per tier). Status of a cell: `ahead` when q is at most @@AHEAD@@ and the ranges are disjoint; `parity` when q is above @@AHEAD@@ and at most @@BEHIND@@, or q is at most @@BEHIND@@ with overlapping ranges; `behind` when q is above @@BEHIND@@ and the ranges are disjoint; else `inconclusive`. "At least as good" holds for the cell when it is `ahead` or `parity` in BOTH p50 and p99. Thresholds: @@BEHIND@@ is about twice the 5 percent same-arm spread of the state table (@@spread_s@@ and @@spread_d@@; the generator asserts it); @@AHEAD@@ is the mirror. The existing rows put every tiervec tier at most @@worst_ratio@@ of `JV-100` (harness copies, profile mismatch included), so the bar leaves headroom and a `behind` result would be a surprise.
- T42 (claim size). A sentence "tiervec is N times faster at equal recall" is quoted only when q is at most 1/1.3 = @@CLAIM@@ with disjoint ranges in BOTH p50 and p99 (the draft named p50; both is the stricter reading adopted here), with 5 valid JVMs per arm (the repetition rule: 1.3x or more needs 5 or more fresh JVMs), and with the note that it is a screen on the untimed lane; N is the smaller of the two factors, rounded down to 0.1. A cell with q between @@CLAIM@@ and @@BEHIND@@ is quoted as `ahead` or `parity` without a factor. Top-up: every cell whose p50 q is above @@CLAIM@@ and below 1.30 and for which fewer than 4 of the 5 paired ratios (`X rep i / Y rep i`) lie in @@AHEAD@@ to @@BEHIND@@ gets 5 more fresh JVMs per arm of that dataset (`THREEWAY_BATCH=2`, repetitions 6 to 10, same SHA and ground truth), reported as a second batch next to batch 1 and as a combined table (80 percent words), never merged silently. By construction an `ahead` cell with q between @@CLAIM@@ and @@AHEAD@@ asks for the top-up; the screen is allowed to stay a screen.
- T43 (recall guard). At ef 100 the median recall of a tier arm is not below the matched jvector arm's by more than @@RG@@ (a curve that sits lower makes the interpolation read at a different ef; both curves are in the table). A miss makes the cell's verdict `NOT SHOWN`; the cells are still read at their interpolated recall.
- T44 (build guard, no speed claim). The recall-run build seconds of a tier arm over the jvector arm of the same profile are at most @@BG@@, by status words over the paired ratios (`ok` = `below`, `breach` = `above`). Source: the tier layouts build at @@b_tier_lo@@ to @@b_tier_hi@@ of `JV-100` across both datasets in the existing rows (T1-200: @@bT1_s@@ s and @@bT1_d@@ s against JV-100 @@bJV_s@@ s and @@bJV_d@@ s), and the single-thread mutable graph `G-200` builds at @@bG_s@@ (sift128) and @@bG_d@@ (dbpedia768) of it. @@BG@@ is about twice the largest existing tier ratio; it is a generous screen: it flags the one-thread builder on dbpedia768 but NOT on sift128 (@@bG_s@@ is below @@BG@@), so it does not separate the two cases there.
- T45 (memory guard). `bytes_held_mb` of a tier arm at most @@HG@@ of the matched jvector arm's, same status words and pairing. Existing T1 over JV-100: @@h_s@@ (sift128) and @@h_d@@ (dbpedia768); largest of the three tiers @@h_hi@@. RSS after the sweep has NO bar and is reported with its ratio; the existing rows have the tier at @@rss_ratio_s@@ (sift128) and @@rss_ratio_d@@ (dbpedia768) of JV-100 (@@rss_T_d@@ MB against @@rss_J_d@@ MB), a gap that held memory does not explain; the report prints `RssAnon` and the heap delta next to it so that the reading can be checked.
- T46 (insert path). For the tier mixed arms `T-100` and `T-200`: `ins_p99_us` at most @@IG@@ in at least 4 of 5 runs (status words) and `fresh_hit_rate` 1.000 in every run (a miss is a VOID reason). The bar is the T18 bar (the 16 long T18 rows are @@ins_lo@@ to @@ins_hi@@ us). jvector (a delta map put: @@jv_ins_p50@@ us p50 and @@jv_ins_p99@@ us p99 in the existing rows) has no bar; the table shows both side by side with the semantics of each in the header.
- T47 (verdict, computed by the scorer, never typed). Per dataset, tier and profile: `AT LEAST AS GOOD as jvector` when T41 holds in both cells (recall 0.95 and 0.99) and T43 is `ok`, else `NOT SHOWN` with the reasons, or `NO VERDICT (incomplete)`. The guards T44, T45 (per tier arm) and T46 (per profile) are printed as `ok`, `breach` or `split`. The matrix is 3 tiers x 2 profiles x 2 datasets = 12 verdicts; profile E is the headline. The cross-profile cells (tiervec 200 against jvector 100: what a user gets by default) are printed descriptively and enter no rule.

## The reading in advance (the outcome number the scorer prints; precedence 0, 4, 5, 6, 3, 2, 1)

0. INCOMPLETE: a decision cell lacks valid runs, a dataset is missing, or a guard is incomplete. No outcome number, no verdict for that dataset.
4. A `behind` cell anywhere in the headline matrix (profile E): tiervec costs more than jvector at ArcadeDB's parameters in that cell. If the cell is a layout arm (T2s or T1t) while T1 holds, it is a regression against T17 (which allows 1.3 against the tier's own graph); the first suspect is the source set (premise 5), then the pin. If T1 itself is behind the existing rows were wrong or the pinned sources differ; the pinned regression cell decides which.
5. T43 miss in the headline matrix, nothing behind: not a failure by itself (equal recall is the fair axis) but it moves the interpolated cells to higher ef where the tiers differ in cost; the cells are read as printed.
6. A guard (T44, T45 or T46) not `ok` in the headline matrix with nothing behind: tiervec is faster per query but pays for it in build time, memory or insert latency, and the report says so in the same sentence as the speed result.
3. No `behind`, but at least one headline cell `inconclusive` (ranges overlap with q above @@BEHIND@@): the top-up of T42 or the timed A/B decides; no sentence of "at least as good" for that tier. (Outcome 3 is new: the draft had no outcome for inconclusive cells.)
2. The headline (profile E) holds everywhere and profile T does not (a `behind`, `inconclusive` or T43 miss at efConstruction 200): the result depends on efConstruction, jvector gains more from the extra build effort than tiervec, and the claim is made at profile E only.
1. T41 holds in every cell of both profiles on both datasets, T43 `ok`, guards `ok`: tiervec's graph tier and its layouts cost no more than jvector's standalone graph at equal recall, on both datasets, on this lane, at ArcadeDB's build parameters and at ours. A screen result, not a speed claim: the next step is the timed A/B on cores 6 and 7 (`T1` against `JV`, A/A control, #240 rules). Where q is at most @@CLAIM@@ the report may say "faster" only after T42.

(The draft's outcome 3, a real engine arm behind or within jvector, belongs to phase 2 and is dropped here; the numbering above is the registered one.)

## What it does not claim

Nothing about ArcadeDB itself: the arm is jvector standalone with the engine's parameters and lifecycle, one JVM harness, not the engine, SQL or Cypher (those add the path costs of `vector-paths-20261028`), and a faithful emulation is a question phase 2 answers. Nothing about speed on other hardware, at 1M vectors, in other dimensions, with quantization (fp32 only), under concurrent queries or with filters (T26 to T29 cover filters separately). jvector 4.0.2 is the version the engine ships, not the newest jvector. A single SHA of tiervec (the one recorded in the rows) and one JDK (25, untimed; the both-JDKs repeat belongs to a result that goes upstream). The foreign-load bar covers the time before each JVM, not the run window. Untimed lane: no cell of this study is a timed A/B and none is quoted as one.

## Run-time estimate (ESTIMATE from the existing rows, not measured)

Computed by the generator: per run, the build seconds of the existing row of the same layout (`T1-200`, `T2s-200`, `T1t-200`, `JV-100`; the mixed arms use the build of the existing cap 1 and jvector mixed rows), plus for recall runs the sweep at the p50 of the existing rows (6 ef values x 4 x 1000 queries, which underestimates the tail), plus @@over@@ s of JVM start, data and ground-truth read, @@wait@@ s of typical wait-for-quiet (ASSUMPTION) and 3 s for the 500-turn loop. EfConstruction 100 builds faster and 200 slower than the rows used, so the figure is an upper bound for the first and a lower bound for the second.

| dataset | seconds per run for one repetition (12 runs) | hours per repetition | hours for 5 repetitions |
|---|---|---|---|
@@est_rows@@

About @@est_s@@ h for sift128 and @@est_d@@ h for dbpedia768 on the untimed lane, @@est_tot@@ h for the two. The draft's estimate for its six arms without the engine arm was (rows quoted from section C of the draft; it had no `T2s-100`, `T1t-100` or separate recall and mixed runs of profile E):

| dataset | seconds per arm (recall run plus mixed run) | hours (5 JVMs) |
|---|---|---|
@@draft_rows@@

If the machine never gets quiet the wait-for-quiet adds up to 120 s per JVM, @@wait_worst@@ h per dataset at most (and those runs are VOID). A T42 top-up adds up to the same again for the datasets concerned. Memory: NEED_GB 7 as the other tier lines (heap 4g, cgroup 6G).

## Procedure notes

- A VOID run is not rerun silently: the wrapper never overwrites, so a replacement is a dated amendment that names the (arm, rep) and the reason, run by a short wrapper call or by hand with the same command line (the `.cmd.txt` file of the run).
- The state table uses harness-copy rows and the pinned build is new: if the pinned regression cell shows the two source sets disagree, the state table stays context and T41 to T47 are read on the new rows only.
- The scorer prints VOID reasons, an INCOMPLETE notice and the outcome number; the verdict is the scorer's text. `--crosscheck` reproduces the draft's tables string for string from the existing rows.
- Phase 2 (a real engine arm) needs `ArcadeIndex` (draft prerequisite P1) and a dated amendment of this section; nothing here changes when it lands.
'''


def fill(t):
    t = t.replace('@@over@@', f'{OVER:.0f}').replace('@@wait@@', f'{WAIT:.0f}')
    for k, v in N.items():
        if not k.startswith('_'):
            t = t.replace('@@' + k + '@@', str(v))
    left = re.findall(r'@@[A-Za-z0-9_]+@@', t)
    assert not left, left
    assert chr(0x2014) not in t and chr(0x2013) not in t, 'dash'
    assert 'pip install' not in t
    return t


out = fill(TPL)
open(OUT, 'w').write(out)
print('wrote', OUT, len(out))
for k in ('worst_ratio', 'spread_s', 'spread_d', 'est_s', 'est_d', 'est_tot', 'bG_s', 'bG_d', 'b_tier_hi', 'diff_tier', 'tv_sha'):
    print(k, N[k])
