# Parallel GC in GraalVM CE Native Image: what it takes (2026-10-23)

Question: can we get a parallel (or concurrent) GC into stock GraalVM CE Native Image, by finishing BellSoft's oracle/graal#5362 or by another route? Our reason: the ArcadeDB native library spends 14-20% of large runs in Serial GC (HotSpot G1: 1-2%), see `../native-alloc-20261022/README.md` and `../native-scale-20261022/README.md`. Our public comment on #5362: https://github.com/oracle/graal/pull/5362#issuecomment-6336918433. Outreach drafts (nothing posted by this note): `OUTREACH.md`.

Everything below was read on 2026-10-23 (gh api, a blob-less clone of oracle/graal at `~/build-scratch/graal-pgc`, public web pages). Nothing was built or run. Effort numbers are estimates and marked as such.

## 1. Short answer

- #5362 is a stalled 2022-23 patch against a GC that Oracle has since rewritten. A rebase is a real port, not a merge, and the crashes were never closed.
- The live route is different: Oracle (Haeubl) and Amazon (Simonis) are bringing native HotSpot collectors (G1, Shenandoah) into CE via a GC glue layer (oracle/graal#12237, graalvm/labs-openjdk#48). It has no release date.
- BellSoft ships a parallel GC today in Liberica NIK (`--gc=parallel`). That is the only parallel GC a user can get now.
- Licence blocker for the G1/Shenandoah route: HotSpot GC files are GPLv2 only, with no Classpath Exception (section 6). This must be answered before we count on it for Apache-2.0 wheels.
- Recommendation: push route B (G1/Shenandoah glue) with testing, plus ask Oracle the licence question; keep #5362 as a measured fallback, not as a project to start now (section 7).

## 2. Status of #5362 and what landed upstream

- #5362: open, `[WIP] Parallel garbage collector`, opened 2022-11-04 by petermz (Peter Zhelezniakov, BellSoft), 137 commits, +1232/-390 in 35 files, `mergeable_state` dirty, labels `OCA Verified` and `ibm-redhat-interest`. Last PR commit 2023-07-17; last human comment 2023-09-20 (before ours on 2026-10-22). Assignee: christianhaeubl.
- Design: `-XX:+UseParallelGC` (later `--gc=parallel` in Liberica NIK), only the grey-object scan runs in parallel, worker threads allocate in thread-local chunks, forwarding pointers installed with CAS, chunk queue (`parallel/ParallelGC.java` 500 lines, `ChunkQueue.java` 108 lines). Max 8 workers (agreed 2023-04-04). Original PR: incremental (young) GCs disabled, always a full GC.
- Oracle's own version exists: **oracle/graal#6909** `[GR-44787] Parallelize full garbage collections`, opened 2023-06-29 by `graalvmbot` (the internal-review mirror), 135 commits, head branch `oracle:chaeubl/GR-44787-v6` (still exists), `OCA Verified`, still open, last update 2023-07-02, no comments. It differs from #5362's head in 2 files (36 lines). So Oracle took the work in-house under ticket GR-44787 and stopped around the same time as the AArch64 crashes. #6217 (unattached threads PoC), #6349, #6551 were closed by Haeubl on 2023-06-29 as "outdated; #5362 is the PR that will be integrated eventually".
- Landed from this thread: only prerequisite #6374 (make the core of the serial GC uninterruptible, merged 2023-04-27). Nothing else. On master (5caf9b3, 2026-10-22) there is no ParallelGC class, no GC worker threads, no `UseParallelGC` option in genscavenge (the only hits are the native-image driver passing `-XX:+UseParallelGC` to the JVM running the builder).
- What Oracle did instead in genscavenge since 2023-09 (614 commits in the dir since the PR's merge base): in-place mark-compact old generation (`-H:+CompactingOldGen`, opt-in in GraalVM for JDK 23 / 24.1, **default in GraalVM 25.1** with the new `Adaptive2` policy, commit f590caa82f2, 2026-02-04 in this clone's history), card-marking changes, pinned-object handling, `ReduceInitialCardMarks`, plus the native-GC infrastructure for G1 (`com.oracle.svm.core.gc.shared`, `com.oracle.svm.core.g1`, first commit 2025-10-15). All of that is single-threaded for Serial.
- Important consequence: the default full GC on current CE is no longer a copying scan. #5362 parallelises the copying (Cheney-style) scan of the old generation. With `CompactingOldGen` on (default), full GC is mark, plan, fixup, compact (`CompactingOldGeneration`, `compacting/*`, about 1000 lines), all single-threaded. #5362's code is reachable only with `-H:-CompactingOldGen`, and young GCs stay serial. Whether that helps ArcadeDB depends on how much of our 14-20% is young versus full GC, which we have not measured (phase 0).
- No Oracle roadmap statement about a CE parallel GC exists anywhere I could find. The only statements are Haeubl's 2023-04-27 comment ("this PR will be part of the Community Edition"), the 2023-06-29 closing comments, and the docs on master that say "G1 ... (Not available in GraalVM Community Edition)" (`docs/reference-manual/native-image/MemoryManagement.md`, `BuildOutput.md`). Umbrella issue #2386 "Native Image GC Improvements" (2020) is open.

## 3. Other vendors

- **BellSoft Liberica NIK**: ships ParallelGC. 23.0 (June 2023) experimental, 23.0.1 added Windows; docs say "Serial and Parallel GCs are production-ready in Liberica NIK 24.0.0" (page published 2023-10-17, selector shows 25.0.4.1+1); NIK 25 (Sept 2025, support to April 2027) page says "Liberica NIK, however, includes Parallel GC" versus CE with only Serial. Enable with `--gc=parallel` at build time, `-XX:ParallelGCThreads=N` at run time (default one per core, max 8). Latest release 25.0.4.1+1/+2, 2026-08-21. Release notes 25.0.2/25.0.3/25.0.4.1 do not mention ParallelGC either way. **Not confirmed**: whether NIK 25's parallel GC works together with the compacting old generation. No source is public: github.com/bell-sw/LibericaNIK is a README only (EULA binaries); petermz/graal `parallel-gc` branch stops 2023-07-17, fork last pushed 2024-04-25. Terms are a BellSoft EULA, unread; check against the Apache rule before using NIK as a toolchain.
- **Mandrel (Red Hat/IBM)**: no issue or discussion on a native GC (searched `graalvm/mandrel`). The only link is the `ibm-redhat-interest` label on #5362. Mandrel's GC is CE's Serial.
- **Amazon (simonis)**: Shenandoah and generational Shenandoah in CE via oracle/graal#12237 (section 5).

## 4. Rebase gap (measured)

Test merge of the PR head onto master, `git merge --no-commit --no-ff`, aborted afterwards. Merge base e748693 (2023-06-26), PR head 3e57bab (2023-07-17), master 5caf9b3 (2026-10-22). Raw files: `~/build-scratch/{conflicts.txt,pr-files.txt,merge.out}`.

| measure | value |
|---|---|
| files changed by the PR | 35 (+1232/-390), 2 new (`ParallelGC.java`, `ChunkQueue.java`) |
| files that conflict on master | 30 of 35 (29 content, 1 deleted on master: `GenScavengeGCFeature.java`) |
| conflict hunks | 73 |
| most conflicts | `Space.java` 14, `ReferenceObjectProcessing.java` 6, `GCImpl.java` 6, `YoungGeneration.java` 4, `HeapChunk.java` 4, `GreyToBlackObjRefVisitor.java` 4, `VMErrorSubstitutions.java` 3, `SubstrateOptions.java` 3, `SerialGCOptions.java` 3, `SerialAndEpsilonGCOptions.java` 3 |
| master churn in genscavenge since the base | 614 commits; dir diff 121 files, +14080/-6449 |
| master churn in all of substratevm | 9864 commits |
| commits touching PR files since base | `SubstrateOptions` 363, `HeapImpl` 121, `GCImpl` 111, `VMThreads` 79, `ThreadLocalAllocation` 70, `PlatformThreads` 56, `ObjectHeaderImpl` 32, `Space` 31, `HeapChunk` 28 |
| #6909 (Oracle's version) onto master | same: 30 files, 73 hunks |

Beyond textual conflicts, the port also has to adapt to: the compacting old generation default (above), package moves (`com.oracle.svm.guest.staging.*`, `com.oracle.svm.shared.*`), the rewritten thread/safepoint code (Haeubl added "walk the thread list while not at a safepoint", 2026-03), new GC option validation, and the pending `GenScavengeGCFeature` replacement. Rebasing is a re-implementation guided by the old diff.

## 5. Open crashes and design questions in the thread

Crash and failure reports (all by christianhaeubl unless noted; petermz could not reproduce most):

| date | where | symptom | status |
|---|---|---|---|
| 2023-03-14 | allocation micro-benchmark, Linux AMD64, 25 GC workers | NPE in `GCImpl.promoteObject` via `walkObjectArray`, crash within seconds | fixed 2023-03-30: unaligned chunk `Space` set to null between extract and append |
| 2023-05-08 | DaCapo/Renaissance | "random crashes" | partial fixes |
| 2023-05-12/16 | petermz: reference processing read the header twice; assertion read size from a half-copied object | races | fixed (he ran fop, sunflow, avrora for 12+ h) |
| 2023-05-17 | Renaissance `fj-kmeans`, others | NPEs; random segfaults while an object is promoted by a worker; `VMError.shouldNotReachHere()` at `InteriorObjRefWalker.java:91` (invalid hub); SIGBUS on macOS/AMD64 and Linux/AArch64 | open then |
| 2023-05-24 | Oracle internal tests | several workers fail in the same GC (segfault or "Object with invalid hub type"); old-gen `WeakReference` objects in registers; pattern depends on heap shape/timing. Advice: no assertions or verification (they hide races), all optimisations on, `stress -c` load, small heap | open |
| 2023-06-20 | petermz | reference-processing races, uninitialised headers read | fixed (59c56b0) |
| 2023-06-28 | Haeubl | `retractAllocationParallel` used `originalSize` not `copySize`; with compressed refs the forwarding pointer destroyed the array length | fixed by Haeubl |
| 2023-06-29 | Haeubl | "solved most issues"; **still crashing on AArch64**: after a GC, invalid references in the heap (missed or unadjusted references; memory-model race suspected) | open |
| 2023-07-20/25 | petermz fixed unaligned-chunk remembered-set bit | Haeubl on 07-25: AArch64 crashes **still happening** | open, last word |

Open design questions from the reviews:
1. Threads: Haeubl moved from unattached threads (#6217 PoC) to normal Java threads (2022-12-12 comment says unattached would cause too many issues), then back to unattached in #6551 (Unix only; Windows needs `PlatformThreads` unmanaged thread-local functions). Final state was never merged.
2. Young GC: the original disables incremental GCs; Haeubl asked for serial young GCs with parallel full GCs. Remembered sets are not thread safe.
3. Worker count: Haeubl saw slowdowns above 8 workers on 36 threads; cap of 8 agreed, but the heuristic copied from HotSpot was to be replaced.
4. Fragmentation and max RSS: partially filled per-thread chunks (about 16 MB wasted with 8 workers); fixed by remembering the last scanned offset (RSS about equal to Serial). Asked to keep measuring RSS via `/usr/bin/time`.
5. Memory-model questions from koutheir (2023-09-06): forwarding pointer installed before the object is copied (petermz: safe because chunks are queued only when full), and false sharing of `GCWorkerThreadState` entries (not resolved; 2048-byte padding was slower in petermz's tests).
6. Missing: AArch64 stability, root scanning in parallel, post-GC cleanup, heap verification with worker threads (needs lightweight uninterruptible logging), Windows (BellSoft did it downstream).

Independent positive data: chflood (2023-02-09), old `GCOld` benchmark: beat Serial with 2 threads and scaled to 8. petermz's PR charts: BigRamTester and HyperAlloc, 8-core i7, pause times only. SergejIsbrecht offered aarch64 testing on a large event application (2023-04-27); no result was posted.

## 6. Route B (G1/Shenandoah glue) and the licence question

State (read 2026-10-23):
- oracle/graal#12237 "Integrate the Shenandoah/Generational-Shenandoah GC into Native Image" (simonis/Amazon, 2025-09-25): "The GraalVM team will add the required interfaces and glue code which is already used to integrate G1 into SubstrateVM (but *not* the G1 code itself) to GraalVM CE." Restrictions listed: Linux amd64 and aarch64 only; one Native Image isolate per process (global C++ state). The collector is built as a static (`.a`) or shared (`.so`) library from a modified subset of OpenJDK and linked with, or loaded by, the image. thomaswue confirmed shared-library deployment is a supported idea.
- The Java side already sits in oracle/graal master: `com.oracle.svm.core.g1`, `gc/shared`, `G1Library.java` (C ABI `svm_g1gc_*`, version 250501). The G1 C++ is not in oracle/graal; it comes from graalvm/labs-openjdk (PR #48 `[GR-77360] G1 support for Native Image`, open since 2026-09-11, branch `chaeubl/GR-77360`; Haeubl 2026-09-30: syncing with the internal repo "until we are ready to integrate", busy).
- Simonis (2026-09-29): G1 and Shenandoah (passive, satb, generational) build and run on GraalVM CE 25.4.4 from his branches `simonis/labs-openjdk@GR-77360-GenShen` and `simonis/graal@GR-70306-upstream`. Renaissance results; SPECjbb 32 CPU, 8 GB heap: Serial 9640/800 max/critical jOPS, Shenandoah 15600/15540 (2026-08-14).
- Docs on master still say G1 is "not available in GraalVM Community Edition". No release or date is given anywhere.
- Runtime GC selection (so a single image could carry several GCs): Oracle said "actively developing" in #10973 (2025-04) per `OUTREACH.md`; I did not re-read #10973.

Licence facts (read from graalvm/labs-openjdk `jdk25` on 2026-10-23):
- `src/hotspot/share/gc/g1/g1CollectedHeap.cpp`, `gc/shenandoah/shenandoahHeap.cpp` (also copyright Red Hat and Amazon), `gc/parallel/parallelScavengeHeap.cpp`, `gc/shared/collectedHeap.cpp`: header says "GNU General Public License version 2 only". **No "Classpath exception" sentence.** Compare the SubstrateVM Java files (and #5362's `ParallelGC.java`), whose headers add "Oracle designates this particular file as subject to the 'Classpath' exception".
- `LICENSE` = GPLv2. `ASSEMBLY_EXCEPTION`: OpenJDK code is GPL2 only; "Linking this OpenJDK Code statically or dynamically with other code is making a combined work... the terms and conditions of GPL2 cover the whole combination." The special exception only lets you link with "certain code licensed by Oracle" (Designated Exception Modules) and distribute the executable under GPL2. `ADDITIONAL_LICENSE_INFO`: the Classpath Exception applies to "certain files" and is for combining with independent modules. Nothing there covers third-party Apache-2.0 code.
- I found no GraalVM statement on licensing of CE native images built with G1/Shenandoah (searched #12237, labs-openjdk#48, simonis README, docs).

What this means, as facts versus reading (not legal advice):
- Today our wheels link SubstrateVM files that carry the Classpath Exception, so the Apache-2.0 application code in the image is fine. That is the existing basis.
- If G1 or Shenandoah C++ (GPLv2 only) is linked statically into the native library, the GPL2 text above says the combination is covered by GPL2. Apache 2.0 is generally treated as incompatible with GPLv2-only (FSF position). Then we could not distribute the combined `.so` under Apache 2.0 terms. This would block the wheels, or force a separate GPLv2-labelled variant with a source offer for everything in the image, which conflicts with our rule that shipped artefacts stay Apache 2.0.
- If the collector is a separate `.so` loaded at run time, the ASSEMBLY_EXCEPTION wording ("statically or dynamically") still treats it as a combined work. Whether a separate library plus the GC ABI counts as one work is a question for counsel and for Oracle.
- Oracle can answer a part of it: they own the copyright of Oracle-authored files and could add an exception, but Shenandoah files also carry Red Hat and Amazon copyright (GPLv2 only), which Oracle cannot relicense.
- Route A (#5362) has none of this: new Java files in SubstrateVM under the same GPLv2 + Classpath Exception headers, new contributions under the OCA.
- Action: ask Oracle (Haeubl, Wirthi, Alina Yurenko) directly in the #12237 thread: under which licence terms will the G1/Shenandoah library be available for CE, and does the Classpath Exception or an equivalent cover applications linked with it? Then get a lawyer's reading before any wheel ships it. Until then treat route B as "usable for measurement only".

## 7. Routes compared

| | A: finish #5362 (parallel Serial GC) | B: G1/Shenandoah glue in CE (#12237, #48) | C: runtime GC selection (#10973) | D: Liberica NIK `--gc=parallel` |
|---|---|---|---|---|
| who does the work | us, with BellSoft (petermz) and Oracle review; Oracle owners must approve | Oracle (Haeubl), Amazon (Simonis); we test | Oracle | BellSoft (exists) |
| what we get | parallel copying scan of old gen on `-H:-CompactingOldGen`; young GC serial; default full GC (compacting) not covered | concurrent, parallel, generational; G1 1-2% is our HotSpot reference | one image with several GCs | parallel, production-ready per BellSoft docs for 24.0.0 |
| platforms | all Linux, macOS, Windows (Unix only in #6551) | Linux amd64/aarch64, single isolate | n/a | per BellSoft |
| licence | clean (CPE) | **GPLv2 only, open question** | n/a | BellSoft EULA, unread |
| effort (estimate) | months, uncertain, see section 8 | ours: days to test; theirs: unknown | unknown | ours: about one day to measure |
| earliest for a stock CE user | next CE release after a merge; no merge in 3 years | no date; labs-openjdk branch buildable now on CE 25.4.4 | no date | now, but not stock CE |
| probability of landing | low (Oracle owners silent, GC redesigned) | moderate (active code and owners) | unknown | n/a |

Which to push: B. It is the only route with owners who are active this month, it gives the pause profile we want (G1), and our data can help (a non-SPEC workload with 14-20% Serial GC). Most useful help: (1) paired A/B pause and throughput numbers of our ArcadeDB bulk load on Simonis' CE 25.4.4 G1 and Shenandoah builds, x86-64 and AArch64 (we already offered on #12237, comment 2026-10-23); (2) feedback on the single-isolate limit for embedded Python (we create one isolate per process; verify); (3) an AArch64 CI lane for their branches; (4) the licence question. Keep #5362 alive as the fallback only if phase 0 shows our GC time is mostly full GCs in copying old gen, which is unlikely given the compacting default.

## 8. Who decides, and what Oracle asked for

Decision makers (from OWNERS.toml, CENSUS.md, the last 100+ commits to genscavenge; GitHub handles):
- Code owners of `genscavenge` (both must approve, `all = [...]`): **Christian Haeubl** `@christianhaeubl` (Oracle; 41 of the last-year commits in the API sample of 100, 207 since 2023-09, author of the unattached-threads PoC and all #5362 reviews, also sole owner of `gc/` and `g1/`) and **Peter Hofer** `@peter-hofer` (Oracle; compacting old gen, 8 recent commits, 117 since 2023-09).
- Others active in genscavenge 2026: Josef Eisl `@zapster` (17), David Kozak `@d-kozak` (11), Matteo Basso `@mbasso`, Michael Haas `@MichaelHaas99`, Doug Simon `@dougxc`.
- Native Image Technical Area Lead: Christian Wirth `@wirthi`. Project Lead: Thomas Wuerthinger `@thomaswue` (replied on #12237). Developer Advocate Lead: Alina Yurenko `@alina-yur`. Backports lead maintainers: Karm (Michal Babacek) `@Karm` for graalvm-community-jdk25u, Foivos Zakkak `@zakkak` for jdk21u.
- External: `@petermz` (BellSoft, author), `@simonis` (Amazon, G1/Shenandoah), `@koutheir` (reviewer).

What Oracle asked for (2023): benchmark scalability and RSS (`/usr/bin/time`), cap on worker threads, stress runs under load without assertions or heap verification with all optimisations, DaCapo and Renaissance via `mx benchmark`, small heaps to force many GCs, no regression in stability or performance, thread-safe reference processing, parallel full GC with serial young GC, documentation of the design, try/finally around locks, no streams, `VMError.guarantee` after malloc, `mx checkstyle` clean, and benchmarks of the change in isolation after #6374.

Legal prerequisites to contribute code to oracle/graal:
- `CONTRIBUTING.md` (master): the Oracle Contributor Agreement applies to all contributions; signing it is the prerequisite for the Committer role; a merged PR makes you a Committer. `CODING_ASSISTANTS.md`: AI-assisted contributions are accepted, the OCA still applies, the contributor is responsible for them (read it before sending AI-written code).
- oca.opensource.oracle.com offers an **Individual** and a **Company** Oracle Contributor Agreement. The PR bot adds the `OCA Verified` label when the author is a signatory (both #5362 and #6909 carry it). I could not read the text of either agreement or the FAQ (the pages returned only navigation), so who must sign when is unverified. The general rule: an individual signs the Individual OCA for work done on their own behalf; a company OCA is for work an employer owns, signed by an authorised officer. For us: the PR author (Taewoon, as GitHub `tae898`) signs one of them, chosen by whether the code is HumemAI's work. Taking over petermz's commits keeps his authorship (BellSoft copyright lines are in the files); we should ask him first.
- Pre-checks before signing: read the agreement text, and decide Individual versus Company with counsel, since HumemAI owns the benchmark work.

## 9. Phased plan for route A (if we ever do it)

Phase 0, decide whether it can help (about 1 day, laptop, via `tools/ab.py --noise`): split our GC time into young versus full GCs and measure pause lengths (`-XX:+PrintGC`/GC summary or JFR in the native library). If most pause time is young-GC promotion, #5362 will not help and route A is dead. Also run Liberica NIK 25 `--gc=parallel` once on the ArcadeDB bulk load as a free upper bound (download is about a few hundred MB, mini is for timed jobs, one at a time; first read the BellSoft EULA against our Apache rule).

Phase (a), nudge (done in part, hours): our #5362 comment, the 2026-10-23 #12237 comment, drafts in `OUTREACH.md`. Expect a slow or no answer from Oracle (silent since 2023). Honest size: negligible effort, low yield for #5362.

Phase (b), rebase and build CE with it (2-4 weeks estimated for a developer who knows the SubstrateVM GC code; unknown for us). Work: apply the 35-file diff onto master by hand, 73 conflict hunks, then port to compacting old gen (new design for parallel mark/plan/fixup/compact is months, not weeks; a copying-only port covers `-H:-CompactingOldGen`). Build needs: `mx` plus a labsjdk, `mx build` of substratevm and a CE standalone. Estimates, not measured: 16 GB RAM or more, 8+ cores, 30-90 minutes per clean build, 10-20 GB disk, and rebuilds per iteration. Run only through `.notes/bench/tools/quiet_build.sh` (declare NEED_GB, one big build per job), never during the 02:00-09:00 KST night queue.

Phase (c), reproduce and fix the crashes (2-8 weeks estimated, genuinely uncertain, may not converge). Oracle and BellSoft worked on this for 8 months (2022-11 to 2023-07) with two experienced GC engineers and ended with open AArch64 failures. Method: Renaissance and DaCapo via `mx benchmark` on x86-64 (laptop, mini) without assertions, with `stress -c`, small heaps; AArch64 on GitHub's free `ubuntu-24.04-arm` runners (free for public repos, no cost; confirm the repo is public; 4 vCPU, 16 GB RAM, 6 h job limit, so a CE build fits only barely and races will need many iterations; paid larger runners are out of budget). The AArch64 failure was invalid references after GC, likely a memory-ordering bug in forwarding/copy or reference handling.

Phase (d), our numbers (2-3 days after a working build): paired `ab.py` runs on the ArcadeDB bulk load, Serial versus parallel, pauses and throughput, RSS, JDK 21 and 25, x86-64 and AArch64.

Phase (e), upstream (weeks to months, outside our control): OCA, new PR based on #6909's branch ideas, reviews by Haeubl and Hofer, Oracle's internal gate.

Total for A: realistically 2-4 months of focused work with a real chance of failing in (c) or of Oracle not accepting. Not recommended before phase 0 and before B's licence answer.

Cheaper parallel actions for route B (days): build Simonis' branches on CE 25.4.4 when the laptop budget allows, run our workload, report; ask the licence question; offer an AArch64 CI job.

## Phase 0 result (2026-10-23 11:47 KST, repros/gc-split-native-20261023/out/report.md; untimed single runs, dev1 wheel, 8 GB heap)

GC share of wall over all phases: 9.7% at 1 client thread, 14.6% at 4 (docs load 21.8% and 40.2%, graph load 31.3% and 22.4%). Young (incremental) collections are 73.5% (T1) and 71.6% (T4) of GC time; inside them scanGreyObjects (the copying scan) is 82.0% and 79.8%, dirty-card roots 15-18%. Full collections (compacting old generation) are the rest, about half of it their own grey scan and a quarter fixup. #5362 says "Incremental collections are not yet supported, so effectively OnlyCompletely collection policy is enforced", and Oracle's #6909 is "Parallelize full garbage collections": neither touches the young collections where most of our GC time goes, and the full-GC path they parallelise is the copying one that the compacting old generation replaced. Decision: route A (#5362) is out for this workload; route B (#12237 G1/Shenandoah, generational with parallel young collections) is the one that fits, blocked on the licence answer for shipping, open for measurement.
