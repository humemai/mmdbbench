<!-- REMOVE WHEN: the Nov 1 native go/no-go is decided and recorded in DECISIONS; fold the numbers there. -->
# Native image, phase 3: Highway SIMD inside the image, and the phase 2 fixes (2026-10-22)

Written by the parent from the phase 3 agent's hand-back (the agent's own file write was refused). Raw files in this folder: `parity-native-3.tsv`, `vector-native3-*.log`; branch `native-spike` (pushed). Untimed laptop numbers, one run each: directions, not ab.py figures.

## Highway (jvector 4.0.2's native provider) in the image
- It loads: `arcadedb_n_diag` reports `NativeVectorizationProvider`, log `Highway ISA tier: avx2`. FFM works in GraalVM CE 25.0.2 with `foreign.downcalls` metadata for the 21 signatures, reflection entries and `--enable-native-access`.
- jvector's `LibraryLoader` tries `System.loadLibrary("jvector")` first, so `-Djava.library.path=<dir>` with a file named `libjvector.so` loads in the image (checked 2026-10-22 under strace, provider NativeVectorizationProvider); the jar's `libjvector-<arch>.so` name is not found that way, and its resource fallback looks at the jar root while the image registers the file under META-INF/versions/22/. Our shadow loader (directory of `libarcadedb.so`) is therefore unnecessary: ship `libjvector.so` beside `libarcadedb.so` and set java.library.path through ARCADEDB_NATIVE_ISOLATE_ARGS (earlier text said the loader "cannot work in an image": too strong).
- **Per call: 24.5 us at -Os, 8.4 us at -O3** (heap and off-heap segments alike), against 0.34 us scalar in the image and 0.14 us on a JVM. Probable cause (unchecked): the downcall MethodHandle is created at run time and invoked through the slow path instead of being compiled to a direct call.

| setup (100k vectors; load / build / 1,000 searches, s) | load | build | search |
|---|---|---|---|
| JPype (JVM) | 8.8 | 122.6 | 1.28 |
| phase 2 image (Panama code, scalar in the image) | 24.4 | 179.6 | 2.42 |
| Highway in the image | n/a | killed at 7.3k of 100k after 14 min | n/a |
| scalar provider in the image | 26.6 | 240 | 3.0 |
| Panama + `-H:+VectorAPISupport`, `-march=x86-64-v3` | 28.2 | 4,283 | 11.1 |

Phase 2's `-march=compatibility` gave Vector API species 64, so phase 2's flag test was invalid; with x86-64-v3 the Vector API path is far slower still. No SIMD route in this GraalVM CE beats the phase 2 image.

## The six phase 2 parity failures: all fixed
- Integers beyond 64 bits (4): `Json` refuses them (as the JPype path does).
- Non-str dict keys (1): a tagged map keeps them.
- Named-parameter order (1): not a binding bug. `SqlAstInspector` walks the AST by reflection and the image had no field metadata, so it saw nothing; fixed with `allDeclaredFields` on 220 classes. This also affected the read-only and parallel-safety checks that use the inspector.

## Coverage
- Added: `new_vertex`/`new_document`, edge helpers, `Result.get_*`, `lookup_*`, columnar paths (`to_columns`, `to_arrow`, `to_polars`), `insert_columns`/`insert_dataframe`/`insert_arrow`.
- Parity: 669 passed, 12 failed (all in newly enabled tests; the original 6 pass), 261 not yet on native (was 483).
- Still missing: GraphBatch, async, the vector-index wrapper, import/export, UDFs, the Arrow C interface.

## Against the Nov 1 gates (PLAN-26111 P4d)
- Suite passes: no (12 failures, 261 not ported).
- Speed close to JPype on the paper's lanes via ab.py: no figures yet; vector search 1.9x slower at best.
- Vector SIMD: no working route (Highway per-call cost, Vector API slower).
Open lead: make the FFM downcalls direct calls (handles as build-time constants) and re-measure the per-call cost; if that gets near the JVM's 0.14 us, Highway becomes usable.

## Phase 4 (2026-10-22): Highway through GraalVM C function pointers (ff61ff6e73)
- Route: `@InvokeCFunctionPointer` (no thread transition) behind a NativeSimdOps shadow + FastOps; build-time FFM handles not tried. The first FastOps returned wrong distances (missing the float array base offset); fixed, matches the reference exactly.
- Per call (probe images, cores 12-13, -Os, one run, direction only): direct euclidean_f32 128-d 17-21 ns off-heap, 128-158 ns on a heap segment (pinning 110-140 ns); phase 3 FFM 20,600 ns. Through `VectorUtil.squareL2Distance` over 20k vectors: C pointer 340 ns = scalar in the image 340 ns; FFM 24,500 ns; JVM Highway 140-170 ns.
- 100k check: load 24.1 s, build 288.7 s, 1,000 searches 2.67 s (phase 2 image 24.4 / 179.6 / 2.42; JPype 8.8 / 122.6 / 1.28). The call is no longer the cost; pinning, jvector's wrappers and the image's general code speed are (hypothesis, not profiled).
- Not tried: a batched distance call (one pinned array, many distances per call) in NativeVectorUtilSupport. Oracle GraalVM is ruled out (DECISIONS #197: Apache 2.0, CE only).

## State against the Nov 1 gates
Vector speed red (best native 1.9x JPype on search, 1.5x on build), no ab.py figures, 261 tests need Java-object APIs, UDF callbacks not started. Expected: no-go for the paper's 26.11.1 measurements (they run on the JPype wheel); native continues after the paper.

## Phase 5 (2026-10-22): GraalVM CE 25.4.4.1.1, -O2, default -march x86-64-v3 (native-spike 5eb29ed6ff, 6f38b8805d)
Per call through VectorUtil.squareL2Distance (ns, untimed, cores 12-13): scalar 250-300; Panama with -H:+EnableFallbackCompilation 790; Highway via C pointer 245 (direct 18 off-heap / 85 heap); **Highway via FFM with an unbound handle in a build-time-initialized class 153 (direct 26 heap and off-heap)**, on par with the JVM's 140-170; bound (jextract-style) handle 6,720 (was 20,600-24,500 on 25.0.2 -Os).
100k check (s, load / build / 1,000 searches): JPype 5.2 / 122.8 / 3.00 and 5.7 / 121.3 / 3.36 (search slower than the earlier 1.28, cause not found; other agents loaded the laptop); 25.0.2 phase 2 image 25.3 / 207.1 / 2.49; CE 25.4 scalar 18.2 / 197.5 / 2.51; Panama fallback 18.1 / 642.4 / 3.39; Highway C pointer 18.2 / 268.6 / 2.94; **Highway FFM unbound 18.0 / 197.8 / 2.59, re-run 18.0 / 171.4 / 2.19**; same with -march=native 17.9 / 199.6 / 2.62. Serial GC Adaptive2 (default in 25.4) vs Adaptive: same speed, 196 vs 571 incremental GCs.
Reading: the call is solved; search is near JPype, build 1.4-1.6x slower, load 3x slower (probably our bridge's JSON float-list parameter encoding: ours to fix). Parity unchanged (669 / 12 / 261).
New CE bug: with Vector API on (the 25.2+ default), 25.4.4.1.1 -O2 crashes compiling jvector's `PanamaVectorUtilSupport.dotProductPreferred` (`GraalError: failed guarantee: expected 1 macros + 0 phis ... VectorAPIFromBitsCoerced`); every image reaches those classes, so the default build fails; workaround -H:-VectorAPISupport. Reproduce: native-spike `scripts/phase5-build.sh probe 0 cfp` (log build-probe-cfp-crash.log). oracle/graal issue candidate (near #14748 / #14201), not yet searched or filed.
Builder memory: full images need about 18 GB uncapped; -J-Xmx12g works (6m25s), now in phase5-build.sh with NEED_GB=14.

## Phase 6 (2026-10-22, native-spike de5844aea0): the load path, the build profile, the CE crash reproducer
- Load: per insert (N=20k) the bare crossing is 1.6 us; an id+vector insert was 173 us on the JSON path: Python float formatting 52 us, Java JSON parse about 60 us, engine insert about 60 us. Fix: float32 side buffer (`arcadedb_n_exec_bin` pointer + count, params carry ["B", offset, count], `ARCADEDB_NATIVE_BINARY=0` turns it off): 173 -> 69 us per insert; 100k load 17.7 s -> 6.9-7.6 s. The rest of the gap is the engine insert in AOT code plus about 10 us fixed per statement.
- Build profile (a safepoint-sampling thread, `ARCADEDB_NATIVE_SAMPLE=ms`; perf is blocked, JFR isolate arg rejected), inclusive of 9,168 samples: addGraphNode 95%, searchOneLayer 85%, VectorUtil.squareL2Distance 71% (downcall about 25% of it, wrappers/pinning about 34%), retainDiverse 11%. Scalar and Highway build alike (179 vs 180 s): SIMD is not the lever; general AOT code speed is.
- Same-session 100k table (s, load / build / 1,000 searches): JPype 2.83 / 96.8 / 1.24, 2.97 / 110.5 / 1.48, 2.90 / 107.0 / 1.55; image (Highway FFM, binary) 7.40 / 179.5 / 2.22, 7.39 / 179.4 / 2.18; provider unset 6.93 / 179.7 / 2.15, 7.39 / 184.9 / 2.00; JSON path 17.74 / 184.1 / 2.27. Image vs JPype: load 2.5x, build 1.7x, search 1.5x.
- CE crash reproducer: vapi-repro/ (JvAll.java 1.2 KB, no ArcadeDB, calls jvector 4.0.2 VectorUtil; one reachability entry `{"type":"io.github.jbellis.jvector.vector.NativeVectorUtilSupport","allPublicMethods":true}` found by delta debugging over 651 entries). `native-image -O2 --no-fallback --add-modules=jdk.incubator.vector` on CE 25.4.4.1.1 fails with `GraalError: failed guarantee: expected 1 macros + 0 phis + 0 proxies + 0 constants + 0 unboxes = 5 SIMD nodes ... VectorAPIFromBitsCoerced` in `PanamaVectorUtilSupport.dotProductPreferred` (VectorAPIExpansionPhase.java:264); hand-written equivalents do not crash. No oracle/graal issue matches; PR #14593 (merged 2026-10-02, after 25.4.4.1.1) "Preserve mask payload phis and proxies in Vector API loop states" may fix it: test a newer CE build before filing.
- Gates: not met (parity 669/12/261, build 1.7x, search 1.5x, no ab.py figures, UDF callbacks not started). The paper's 26.11.1 rows use the JPype wheel; native continues after the paper (off-heap vectors or batched distance calls for the build; the general AOT gap).

## Phase 7 (2026-10-22, native-perf 595c7492f9 + fa1845e9ad, CE 25.4.4.1.1 -O2 -H:-VectorAPISupport): chain7, same session, cores 12-13, untimed one run each on a contended laptop
| setup (100k vectors) | load s | build s | 1,000 searches s |
|---|---|---|---|
| JPype (JVM) | 6.83 | 138.76 | 2.211 |
| JPype (JVM), second run | 3.64 | 147.54 | 1.385 |
| phase 6 image (p6bin) | 8.99 | 279.34 | 2.437 |
| img1: phase 7 (lazy rows, binary reply tail, column insert) | 3.64 | 213.68 | 1.452 |
| img1, second run | 3.53 | 189.94 | 1.384 |
| img1, ARCADEDB_NATIVE_LAZY_CMD=0 | 4.57 | 201.45 | 1.259 |
| img1, ARCADEDB_NATIVE_BIN_REPLY=0 | 3.50 | 199.96 | 3.935 |
| img1, bulk load (insert_cols) | 4.01 | 210.83 | 1.580 |
| JPype insert_columns with tolist | 10.80 | 111.05 | 1.339 |
| img1, -XX:+PrintGC | 3.49 | 187.97 | 1.468 |
| img1, -Xmn1g | 3.55 | 258.22 | 1.458 |
| img2 (byte-identical to img1, sha256 1088707b18853f64...: the variant did not take effect) | 3.54 | 168.19 | 1.323 |
| img2, second run | 3.57 | 168.85 | 1.357 |
| img3: -H:PriorityForceInline on the distance chain | 3.54 | 182.27 | 1.445 |
| img3, second run | 3.48 | 170.00 | 1.360 |

MemorySegment micro-probe (image): `ns/element: float[] 0.593  heap-segment get 0.592  native get 0.703  native set 0.779  heap setAtIndex 0.408` (MemorySegment access costs about what float[] access costs: not a lever).
Reading: load and search are at parity with JPype after the phase 6/7 bridge fixes (binary floats in, binary float tail out; without the tail search is 3.9 s). CORRECTION (parent, same day): img1 and img2 are byte-identical (same sha256), so the img2 rows are two more img1 runs and the 168 s is run-to-run spread, not a lever. The build gap is native 168-214 s (four img1-identical runs) against JPype 139-148 s: about 1.2-1.5x, untimed. Forced inlining (img3, a different binary) gave 170-182 s, inside the same spread; -Xmn1g was slower (258 s). Why img2 came out identical to img1 (phase7-build.sh img2 options) is not yet checked. The gdb stack sampler caught only 3 build-thread stacks (gdb-prof-img1.agg.txt): no usable profile. These are untimed directions; the ab.py native-vs-JPype study on mini lane 2 decides.
