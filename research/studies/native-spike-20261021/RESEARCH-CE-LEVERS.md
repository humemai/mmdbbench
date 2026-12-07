<!-- REMOVE WHEN: the native go/no-go is decided and the upstream reports below are filed or dropped; fold what remains into DECISIONS. -->
# GraalVM CE levers and upstream status of our native findings (research agent, 2026-10-22; the user: "report them all upstream ... find something better online")

Constraint: Apache 2.0, so GraalVM CE only (DECISIONS #197). Unverified items are marked.

## The main news
The spike ran CE 25.0.2. Latest CE is **25.4.4.1.1** (2026-09-22, github.com/graalvm/graalvm-ce-builds); upstream ArcadeDB main already bumped `graalvm.version` to it. Re-measure there before filing anything (phase 5 runs it).

## Levers (CE only)
- Optimization: CE docs: "-O3 and -O2 are identical in GraalVM Community Edition"; default -march x86-64-v3; PGO and ML profile inference not in CE (graalvm.org/latest/reference-manual/native-image/optimizations-and-performance/). Our -Os builds were the slow end (FFM call 20,600 ns at -Os vs 8,400 at -O3).
- Vector API: CE support merged in oracle/graal PR #11255 (2025-05-24); on by default from 25.2 when jdk.incubator.vector is in the boot layer. Fallback-compile bugs fixed after 25.0.2 (#14201 via PR #14368 2026-09-04, #14313, #14255); #14748 still open (Oracle GraalVM 25.4.4). ArcadeDB #10072 (closed 2026-10-15): jvector's Vector API ran lane by lane on CE 25.0.2, 6-27x slower than scalar; forcing scalar took a build from 178 s to 5.7 s.
- FFM downcalls: oracle/graal #12219 "Bad performance of FFM API" open since 2025-09-23 (20x reported on CE 25.0.2; Oracle 2026-05-20: hard to fix in general, not resourced). Fast pattern on 25.1+: an unbound downcall handle in a build-time-initialized holder, address as first argument; bound/jextract handles stay slow. #8113 tracker: "Improve downcall performance (currently always unoptimized)" open. PR #13215 (2026-03-26) intrinsifies MemorySegment.get/set (32 -> 0.09 ns/element in #13825); which CE release carries it: unverified.
- Serial GC: 25.1 adds the `Adaptive2` policy, selectable at run time (`-XX:InitialCollectionPolicy`); sizing via -Xmx/-Xmn/-XX:MaximumYoungGenerationSizePercent; default max heap 80% of RAM. Unquantified.
- 25.3/25.4 compiler: priority inlining default, array-loop vectorization on by default (CE coverage unverified).

## Keeping the JIT (Apache-compatible, startup only)
- JEP 483 (JDK 24) AOT class loading and linking: PetClinic 4.486 -> 2.604 s (42%), needs identical JDK/OS/arch/classpath, JARs only, no --add-opens/--patch-module, no ZGC. JEP 515 (JDK 25) AOT method profiles: 90 -> 73 ms on a tiny example. For the wheel: jlink-trimmed JRE plus an AOT cache created at install or first run, ignored with a warning when stale (JPype classpath fit unverified). CRaC: research project, Linux/CRIU, poor fit inside a Python process.

## Upstream status of the seven findings
| finding | repo | existing | file? |
|---|---|---|---|
| FFM downcall 8,400-20,600 ns | oracle/graal | #12219, #8113 open | comment on #12219 only with new numbers (unbound handle on 25.4) |
| jvector per-call 340 ns (pinning + wrappers) | datastax/jvector | none for images; #761 merged 2026-10-16 (batching, lazy array-backed views), #755 open (temporary allocations) | test jvector main with #761 first |
| -H:+VectorAPISupport build 4,283 s | oracle/graal | nearest #14201/#14313 closed | on 25.4.4.1.1 the build no longer stalls but crashes (Vector API expansion guarantee, needs one reflection entry): FILED oracle/graal#14751 (reproduces on dev 25.5.5 too) |
| jvector LibraryLoader in an image | datastax/jvector | none | not filed: System.loadLibrary("jvector") + -Djava.library.path already works with the file named libjvector.so (checked 2026-10-22) |
| reflection gap hides SqlAstInspector | ArcadeData/arcadedb | none (related #9495, #9628/PR #9687, #10423) | reproduced on arcadedata/arcadedb:26.10.2-native (nested writes pass POST /api/v1/query): REPORTED PRIVATELY as GHSA-84m7-76gh-rm42 per SECURITY.md |
| CE only Serial GC | oracle/graal | documented; Shenandoah request #12237 | no |

## Second pass (2026-10-22, research agent; unverified items marked in its report)
- Closest analogue: Sirix (versioned DB, MemorySegment-heavy, sirixdb/sirix docs/NATIVE_IMAGE.md): CE 25.0.3 `-O3 -march=native` ingest about 25K rec/s native vs 200K JVM (8x slower); on a 25.1-dev EA build the gap was 1.2x (attributed to the MemorySegment get/set intrinsics, oracle/graal PR #13215 / commit 8edcbb77); warm analytic queries 1.5-17x FASTER native, cold first query 4-9x slower; build-time-initialized FFM downcall holders recovered 100-160 ms per query. oracle/graal#13377 (2026-04-21): a DB ingest path 9x slower native, fixed by #13215 (not in 25.0.2; probably in 25.4.4.1.1: confirm with a micro-benchmark).
- What closed the gap there: a newer GraalVM and build-time initialization, not flags or PGO. Quarkus: native "cuts throughput in half" (no numbers). ArcadeDB's own native server docs have no throughput numbers.
- CE manual substitutes for PGO (in `--expert-options-detail` of 25.4.4.1.1, effect unmeasured): `-H:DirectedInline=`, `-H:DirectedInliningRulesFile=` (call-site rules with receiver-type filters), `-H:PriorityForceInline=` / `-H:PriorityNeverInline=`; `--pgo-instrument` is rejected in CE.
- Ranked untried experiments: (1) build-time init of the jvector provider path (devirtualize the distance call; Amdahl bound up to about 1.4x on build); (2) directed/priority force-inlining of addGraphNode -> searchOneLayer -> squareL2Distance; (3) batched distance calls over one pinned/off-heap region (bound about 2.8x on build); (4) GC share probe (epsilon upper bound, -Xmn); (5) MemorySegment micro-benchmark + jvector main with #761. Sent to the phase 7 agent.
- Leyden JEP 8335368 (AOT code compilation, JDK 28) helps warmup only; does not change the trade-off.
- Community: oracle/graal issues with a reproducer get answers within days (#13377); Discussions are thin. A drafted question (not posted) is in the agent report: whether DirectedInline / build-time init let CE devirtualize the hot interface calls.
