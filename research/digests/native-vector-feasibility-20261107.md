# Native (C/C++/Rust) vector index inside the ArcadeDB engine process: facts and a feasibility spike (2026-11-07)

Private notes, never push. Research and design only: nothing was compiled or run, nothing was added to the queue. Read-only against `$BUILD_SCRATCH/arcadedb-main-33e4747` (HEAD `33e4747`; the lifecycle note's commit `a3a5d12457` was used for every `git show`/`git grep`).

Conventions: a URL after a fact is where this session read it (WebFetch returns a small-model digest, so quotes are as reported). `(source: file:line)` is the engine clone at `a3a5d12457`. `(lifecycle)` = a line number taken from `research/engine-vector-lifecycle-20261107.md`, not re-read today. `UNVERIFIED` = not read from a source this session. `(inference)` = my reading. Pass/fail numbers in section 8 are design choices, not source facts.

## 0. What is established (and what is not)

- Engine repo today has no `java.lang.foreign` use and no `System.load*` call in any `*.java` file (full-repo `git grep` at `a3a5d12457`). The only `java.lang.foreign` hit is a polyglot denylist entry (`HostClassLookupFilter.java:96`). Native access appears only as JVM flags in child-JVM tests and in settings text.
- The engine's own vector dependency, jvector 4.0.2, already ships an FFM-called native library (Highway) in its jar, switched OFF by ArcadeDB because "on some CPUs the per-call cost of the native calls made building an index of short vectors was higher than the Vector API's" (source: `GlobalConfiguration.java:1609-1622` area; `engine/pom.xml:83-85`). This is the project's own in-tree evidence that downcall overhead matters for short vectors.
- Official `arcadedata/arcadedb:<v>-native` for linux/amd64 is a fully static musl binary on `FROM scratch` (source: `native/src/main/docker/Dockerfile.native.scratch` header; `docs/native-image.md:117-135`). A statically linked musl program cannot `dlopen` (musl maintainer, https://openwall.com/lists/musl/2021/09/24/6). So a shared-object C++/Rust library cannot be loaded at run time in that image. linux/arm64 is "mostly static, glibc dynamic" on distroless (source: `docs/native-image.md:149-157`, `:300-301`), which can dlopen.
- GraalVM Native Image supports FFM downcalls and upcalls, enabled by default since GraalVM 25, on Linux x64 and four other platform entries, with descriptors registered in the `foreign` section of `reachability-metadata.json` (https://www.graalvm.org/latest/reference-manual/native-image/native-code-interoperability/ffm-api/). The engine's native module is pinned to GraalVM `25.0.2` (source: `native/pom.xml:132`).
- The engine's native metadata file already contains a `foreign` section with two downcall descriptors, `(jlong)->jlong` and `(jlong)->void` (source: `native/src/main/resources/META-INF/native-image/com.arcadedb/arcadedb-native/reachability-metadata.json:5964-5977`). I did not determine what uses them; the only commit where the string `"downcalls"` changes in that file is `33e4747` (subject unrelated: "perf(#10661) ...").
- Upstream has no vector index SPI: `Schema.INDEX_TYPE` is a closed enum, the factory is a string-keyed registry filled by hard-coded calls, and the vector search method lives only on the concrete `LSMVectorIndex` class (section 7).

## 1. Java access mechanisms, JDK 21 versus 25

### 1.1 FFM API (`java.lang.foreign`)

| JDK | state | source |
|---|---|---|
| 19, 20 | preview (JEP 424, JEP 434) | https://openjdk.org/jeps/454 |
| 21 | third preview (JEP 442) | same |
| 22 | final (JEP 454, Release field 22, "Closed / Delivered") | same |
| 25 | final (inherits JEP 454) | same (nothing in it removed) |

- JDK 21 consequence (inference from the preview rule, general JDK practice, not fetched): code using FFM compiled against 21 needs `--enable-preview` at compile and run time and is tied to that exact release. jvector's native provider says it "needs Java 22 or later" (source: `GlobalConfiguration.java` doc of `VECTOR_INDEX_NATIVE_VECTORIZATION`). A provider using FFM therefore needs to be a separate Java 22+ class (multi-release jar or a separate module) with JNI or no native path on 21.
- Flag: restricted methods (`Linker::downcallHandle`, `MemorySegment::reinterpret`; list not complete in the JEP) "are permitted by default but issue a run-time warning ... at most once per calling module"; `--enable-native-access=ALL-UNNAMED` silences it; manifest alternative `Enable-Native-Access: ALL-UNNAMED`. "Restricted methods will be blocked in a future release unless native access is enabled." https://openjdk.org/jeps/454
- JDK 24, JEP 472: JNI `System.load`/`loadLibrary` and binding a `native` method now also warn by default; `--illegal-native-access=allow|warn|deny`, `warn` is the default in 24; "a future JDK release will throw exceptions by default"; the page does not describe JDK 25 behavior. https://openjdk.org/jeps/472 (so for JDK 25, treat `--enable-native-access=ALL-UNNAMED` as required to stay quiet; whether 25 is still `warn` was not read.)
- ArcadeDB's own tests already pass `--enable-native-access=ALL-UNNAMED --add-modules jdk.incubator.vector` to child JVMs (e.g. `engine/src/test/java/com/arcadedb/index/CrashingChildJvm.java:62-64`).

### 1.2 JNI

Available in both JDKs. Needs a `System.load`/`loadLibrary` plus a C shim (`libusearch_jni`) compiled per platform. In JDK 24+ the load warns unless `--enable-native-access` covers the module (JEP 472 above).

### 1.3 Vector API (pure Java SIMD, no native library)

JEP 508, "Tenth Incubator", targets JDK 25; module `jdk.incubator.vector`; "will incubate until necessary features of Project Valhalla become available as preview features" (https://openjdk.org/jeps/508). JDK 21 carries JEP 448 (sixth round by my count from the JEP's list). The flag `--add-modules jdk.incubator.vector` is used by the engine (`engine/pom.xml`, native pom `--add-modules=jdk.incubator.vector`, `native/pom.xml:426`); the JEP page itself did not print the flag.

### 1.4 Call overhead (published numbers)

- JEP 454 states a goal only: access "with overhead comparable to, if not better than, JNI and `sun.misc.Unsafe`"; no benchmark in the JEP (https://openjdk.org/jeps/454).
- One third-party JMH result (SoftwareMill, a power-calculator function): JNI 34.659 +- 0.198 ns/op, Panama `invokeExact` 29.541 +- 0.222 ns/op (reported in a search snippet of https://softwaremill.com/welcome-to-panama/, page not fetched; function is not a vector search).
- `Linker.Option.critical` is described in the OpenJDK tracker as for corner cases that need "the last few nanoseconds"; in JDK 22 it takes a boolean for heap-segment permission (https://bugs.openjdk.org/browse/JDK-8318645, snippet).
- A claim of "4-5x faster than JNI" in blogs could not be sourced; do not use it.
- No source found measures a downcall that passes a 128 to 1536 float query. The marshaling (array copy into a segment) is likely the dominant term for vectors (inference); the spike measures it (section 8).

### 1.5 Ownership and freeing of native memory

- `Arena`: global (never freed), automatic (`Arena.ofAuto()`, freed after GC finds the segment unreachable, timing nondeterministic), confined (closed deterministically, one thread), shared (any thread can close, free may be delayed by synchronization). "The arena that allocates a segment owns its memory." Closing the arena of a library lookup unloads the library. https://openjdk.org/jeps/454
- The JEP does not say who frees a pointer returned by native code: it becomes a zero-length segment that must be `reinterpret`-ed, and the library's own `free`/`destroy` call frees it (same page; inference for the last clause).
- Memory a C++/Rust library allocates itself (the index graph, quantized codes) is invisible to the Java heap and to the JVM's GC. The engine's heap gates are percentages of `-Xmx` (`rebuildMaxHeapPercent`, `deltaCacheMaxHeapPercent`, `VectorHeapBudget`; lifecycle section 2 and table), so a native index is not counted by them (inference: those gates are heap-relative; I did not read `VectorHeapBudget.java`).
- USearch's Java `Index` frees only via `close()` (calls `c_destroy`); "No finalizer or `Cleaner` appears"; docs say always use try-with-resources (source: https://raw.githubusercontent.com/unum-cloud/usearch/main/java/cloud/unum/usearch/Index.java). An index dropped without `close()` leaks native memory.
- GC interaction: heap segments can be passed to downcalls only with the JDK 22 linker option (JEP 454 "JDK 22 changes"); the page does not discuss pinning or GC movement. Native segments are not moved.

## 2. GraalVM Native Image

### 2.1 FFM

Source: https://www.graalvm.org/latest/reference-manual/native-image/native-code-interoperability/ffm-api/
- Finalized in JDK 22 (JEP 454). "Enabled by default starting with GraalVM 25"; the page gives no "experimental/supported" label and does not say when support first appeared.
- Disable with `-H:-ForeignAPISupport -H:+UnlockExperimentalVMOptions`; modules doing restricted operations must be listed with `--enable-native-access=`; with `--tool:llvm-backend` FFM is disabled.
- Every downcall signature must be registered: `foreign` section of `reachability-metadata.json` (`downcalls`, `upcalls`, `directUpcalls`), in `META-INF/native-image/` or via `-H:ConfigurationFileDirectories`; or a `Feature` calling `RuntimeForeignAccess.registerForDowncall/Upcall/DirectUpcall`; the Tracing Agent can generate it. A "direct upcall" to a static method is preferred, "orders of magnitude faster".
- Linker options `captureCallState`, `critical`, `firstVariadicArg` can be put in the config.
- Platforms: Linux/x64, Windows/x64, macOS/AArch64, Linux/AArch64.
- `SymbolLookup.loaderLookup()`, `libraryLookup()`, `Linker.defaultLookup()` supported; "the default lookup is not supported in static executables built with `-H:+StaticExecutable`". Whether `--static --libc=musl` (what the scratch image uses, `docs/native-image.md:131-132`) sets that flag was not read: UNVERIFIED.
- Classes that create downcall handles or upcall stubs in static initializers cannot be initialized at build time; native `MemorySegment`s cannot be in the image heap.
- Engine build args (source: `native/pom.xml:418-434`): `--no-fallback`, `-march=${native.march}`, `${native.opt}` (-O3), `--add-modules=jdk.incubator.vector`, two reflection features, `--initialize-at-run-time` for Netty and HostName. There is NO `--enable-native-access` in that file (the grep pattern `native-access` matched nothing in `native/pom.xml`), so an FFM provider needs that arg added, plus the metadata `foreign` entries.

### 2.2 JNI with a prebuilt library

Source: https://www.graalvm.org/latest/reference-manual/native-image/dynamic-features/JNI/
- Libraries load with `System.loadLibrary()`; the image searches "the directory containing the native image before searching the Java library path"; "as long as the native libraries ... are in the same directory as the native image, no other settings should be necessary."
- JNI access (classes, methods, fields touched from native code) must be declared in `reachability-metadata.json`; the tracing agent writes it. The page does not cover static linking of JNI libraries, `JNI_OnLoad_<name>` or `-H:` link options (UNVERIFIED how to link a JNI lib statically).

### 2.3 Static images and bundled libraries

- Fully static `--static --libc=musl`: "zero dynamic-library dependencies", runs on `scratch`; static glibc "not supported" (https://www.graalvm.org/latest/reference-manual/native-image/guides/build-static-executables/). That guide says nothing on dlopen or JNI in static images. musl static + `dlopen` does not work (openwall link above). The engine docs add: glibc static is excluded because NSS needs dlopen (`docs/native-image.md:134-135`).
- Mostly static `--static-nolibc` (arm64 image): glibc stays dynamic, so a `dlopen` of a bundled `.so` is possible in principle (inference; not tested by anyone I read).
- Consequence for the amd64 scratch image (inference): a native vector library would have to be linked into the image at build time, not loaded; the FFM page says default lookup is unsupported for `-H:+StaticExecutable`, and I have no source on how a build-time-linked C library is bound from FFM in a musl-static image. This is the highest-risk cell and the spike tests it last and separately (section 8, stage S3).

### 2.4 Native shared library (our native Python wheel)

Source: https://www.graalvm.org/latest/reference-manual/native-image/guides/build-native-shared-library/
- `native-image --shared` produces a shared library plus C headers; only `@CEntryPoint` functions with primitive/pointer params are exported; the C host calls `graal_create_isolate` and `graal_tear_down_isolate`; the demo links with `-Wl,-rpath ./`.
- The page says nothing about calling another native library via JNI or FFM from inside such a library, thread attachment details, or dependent-library lookup beyond `-rpath`. UNVERIFIED for our case; the spike tests it (stage S4).
- I did not verify in `bindings/python` how the native wheel loads its library (my grep for `ctypes`/`CDLL` in the wheel sources failed on a shell glob error, not a zero result); the statement that it is loaded by ctypes is the user's.

## 3. What the repositories already do for native access

Checked: engine clone `a3a5d12457` (the only clone of upstream found; no fork clone checked).
- `git grep` for `java.lang.foreign|System.loadLibrary|System.load(|jdk.incubator.vector|enable-native-access|--add-modules` over all `*.java`, `*.xml`, `*.sh`, `*.properties`, `*.json`: no `System.load*`, no `Linker`/`SymbolLookup` in `engine/src/main` (separate grep for `loadLibrary|SymbolLookup|Linker.nativeLinker` in `engine/src/main` returned only the `nativeVectorization` setting and `VectorApiSupport`).
- Vector API users: `SimdTimeSeriesVectorOps.java`, `SimdGraphOlapVectorOps.java`; `VectorApiSupport.java` reports whether SIMD runs and sets `jvector.enable_native_vectorization` from `arcadedb.vectorIndex.nativeVectorization` (JVM scope, default false, `VectorApiSupport.java:91-95`, `GlobalConfiguration.java:1609`).
- jvector's native provider: "jvector copies the library from its jar to the directory `java.io.tmpdir` and loads it from there; if that fails (read-only or noexec directory) it logs a warning and uses the Java Vector API"; chosen once per JVM at first database open; needs Java 22+, Linux x86_64 or aarch64 (setting text in `GlobalConfiguration.java`). Whether this path works inside the native image is not documented in `docs/native-image.md` (its "JVector and SIMD" section only covers the Vector API; UNVERIFIED).
- Native build: `native/pom.xml` (GraalVM 25.0.2 at line 132, comments at 133-146 on static/mostly-static profiles), Docker files `Dockerfile.native.scratch`, `.distroless`, `.native-builder`, features `GrpcMessageReflectionFeature`, `OpenApiModelReflectionFeature`, `org/wildfly/common/Substitutions.java`.
- Crash-test precedent: child-JVM crash tests (`CrashingChildJvm.java`, `RebuildVectorIndexInPlaceCrashTest.java`, `LSMTreeSortedBuildCrashTest.java`) launch a child JVM with the flags above. I read only their command lines. The forced-native-crash test can reuse this pattern.
- Dependabot comment ties `native.graalvm.version`, `graalvm.version` and the builder in `native-image.yml` together and a lint script (`check-native-graalvm-pin.py`) fails on skew (source: `.github/dependabot.yml:63-91`); a spike that bumps GraalVM would trip it.

## 4. Candidate libraries: facts

Reading rule: "C ABI" = a C header with plain functions that FFM or a thin JNI shim can call. Licenses and activity come from the earlier landscape notes (URLs there); new reads are marked.

### 4.1 USearch
- License Apache-2.0, v2.26.6 (2026-10-25), C++11 core, bindings incl. C99 and Java (https://github.com/unum-cloud/usearch).
- C ABI: `c/usearch.h` exports `usearch_init/free/clear`, `save/load/view` (+ `_buffer` variants), `add/remove/rename/reserve`, `search`, `filtered_search`, `get/contains/count`, `change_threads_add/search`, `memory_usage`, `serialized_length`, `usearch_version()`, `usearch_exact_search`; filter is `typedef int (*usearch_filtered_search_callback_t)(usearch_key_t, void*)`; errors via `usearch_error_t` = `char const*` out-parameter, "don't need to be deallocated"; `USEARCH_EXPORT` expands to nothing outside Windows; the header defines no version macro and no ABI-stability statement; scalar kinds f64/f32/bf16/f16, e5m2..e2m3, i8, u8, b1 (https://raw.githubusercontent.com/unum-cloud/usearch/main/c/usearch.h). ABI stability across minor releases: not stated, so assume none.
- Build system: CMake (UNVERIFIED this session; not fetched).
- Thread safety: README: "thread-safe and supports high-performance concurrent operations" (https://github.com/unum-cloud/usearch/tree/main/java); Java Javadoc: "thread-safe for many concurrent reads or many concurrent writes ... Operations except search() and add() shouldn't be called concurrently" (Index.java link above). The two statements differ on mixed add+search; the spike tests it.
- Java binding: a JNI library (`c_*` native methods on a `long` handle). Loads `System.loadLibrary("usearch")` first, falls back to extracting `/usearch-native/<platform>-<arch>/libusearch_jni.so` (then `/usearch-native/libusearch_jni.so`) from the jar. Filtered search is NOT exposed in Java; methods: add/search f32,f64,i8,u8, remove, rename, save/load/view, reserve(capacity, threadsAdd, threadsSearch). Not on Maven Central ("not supported due to Continuous Delivery complexity and poor support for native builds"); fat JAR from GitHub Releases with Linux, Windows, macOS, Android builds (README link above).
- Quantization: f16/bf16, i8, b1 (landscape). Remove: yes, with a README caveat against "frequent removals or major distribution shifts" (README link).
- For FFM the route is the C header; the Java JNI jar is irrelevant to it. Whether a ready `libusearch_c.so` is shipped in releases was not read (UNVERIFIED).

### 4.2 hnswlib (C++ only)
- Apache-2.0, pushed 2026-09-15; add/mark_deleted/resize/label filter/save/load; concurrent adds with adds and queries with queries are safe, mixed add+query is not (README; https://github.com/nmslib/hnswlib, https://api.github.com/repos/nmslib/hnswlib, from the landscape note). No C API.
- What a C wrapper needs (from my knowledge of the header, NOT read this session, UNVERIFIED): opaque handle owning a `Space` plus `HierarchicalNSW<float>`; `extern "C"` functions with try/catch converting `std::exception` to an error code (a C++ exception crossing into JVM frames is undefined, general C++ rule, unsourced); a `BaseFilterFunctor` subclass adapting a C callback for the allow-list; save/load by file path; a reader-writer lock in the wrapper for the add-vs-query rule; `resize_index` is not thread-safe (README). Build: header-only plus a small `.cpp`; per-platform shared objects are built by us.
- A pure-Java port (jelmerk/hnswlib) and a JNA binding (stepstone-tech/hnswlib-jna) exist per the README; their maintenance was not checked.

### 4.3 FAISS C API
- MIT; v1.15.1 2026-09-15 (landscape); `faiss/c_api` has wrappers `Index`, `IndexFlat`, `IndexIVF`, `IndexIVFFlat`, `IndexHNSW`, `IndexLSH`, `IndexScalarQuantizer`, `IndexPreTransform`, `IndexReplicas/Shards`, `MetaIndexes`, binary variants, `index_factory`, `index_io`, `error_c.h/error_impl.cpp`, a `CMakeLists.txt` and `INSTALL.md` (https://github.com/facebookresearch/faiss/tree/main/c_api; listing incomplete). No RaBitQ wrapper file is visible in that listing (listing may be truncated: UNVERIFIED). Error convention, build option name, and ABI stability not read.
- Thread safety: "Faiss CPU indices are thread-safe for concurrent searches ... A multithreaded use of functions that change the index needs to implement mutual exclusion" (https://github.com/facebookresearch/faiss/wiki/Threads-and-asynchronous-calls, from the gaps note).
- Delete: `remove_ids` only for some index types (gaps note, wiki). RaBitQ, TurboQuant SQ in C++ releases (gaps note, changelog); whether they are in the C API is unread.
- Build: CMake, C++; BLAS and OpenMP dependencies, links `libfaiss`; not verified here.

### 4.4 RaBitQ-Library (C++)
- Apache-2.0; v0.8.3; CMakeLists.txt and a `cmake` dir present; "x86-64 requires AVX2/FMA and optionally uses AVX-512; ARM64 uses NEON"; OpenMP via `num_threads=0` respects `OMP_NUM_THREADS`; no C API or shared-library target stated; thread-safety of insert/search not stated; header-only or not not stated; C++ standard not stated (https://github.com/VectorDB-NTU/RaBitQ-Library). So it needs the same hand-written C wrapper as hnswlib, plus a hard AVX2 floor (matches x86 Linux reporting platform; the engine's native image `-march` baseline is a separate matter, see `docs/native-image.md`).

### 4.5 Rust crates with cbindgen
- cbindgen: generates C or C++11 headers from `#[no_mangle] pub extern` functions; types get full definitions only with guaranteed layout such as `#[repr(C)]`; no stability promise for its output; license and crate-type requirements not stated on the page read (https://raw.githubusercontent.com/mozilla/cbindgen/master/docs.md). The crate-type for a loadable library is `cdylib` (general Rust knowledge; the page did not say; UNVERIFIED here).
- Rust reference: `extern "C"` is a non-unwinding ABI; with `panic=unwind` a panic reaching a non-unwinding boundary becomes an abort, native unwinding is undefined behavior; `panic=abort` aborts always; the page gives no ABI stability promise for "Rust" or "C" (https://doc.rust-lang.org/reference/items/functions.html). So a Rust panic inside the library kills the JVM process (abort), it is not a Java exception, unless caught with `catch_unwind` at the boundary (general practice, unsourced).
- DiskANN Rust (MIT, https://github.com/microsoft/DiskANN): workspace crates `diskann`, `diskann-providers`, `diskann-inmem`, `diskann-disk`, `diskann-quantization`, `diskann-label-filter`, `diskann-garnet`, `diskann-bftree` and others; no C API or FFI crate stated; no releases or crates.io versions shown; no stable-API statement; described as "a composable library" where providers implement a `DataProvider` trait. So the C ABI would be our own crate (a `cdylib` exposing a fixed provider), written against an unversioned API.
- turbovec (MIT per landscape): workspace members `turbovec` and `turbovec-python`; resolver 2; release profile `lto = true`, `codegen-units = 1`, `opt-level = 3`; member crate-types, deps and rust-version not read (https://raw.githubusercontent.com/RyanCodrai/turbovec/main/Cargo.toml, partial). Brute-force scan, id allow-list, add/remove (landscape).

### 4.6 Summary table

| library | C ABI today | we write | filter in C | mixed add+search | build | license |
|---|---|---|---|---|---|---|
| USearch | yes, `c/usearch.h` | nothing for FFM; JNI jar exists | callback `usearch_filtered_search` | README yes; Javadoc says no | CMake (unverified) | Apache-2.0 |
| hnswlib | no | C wrapper + locks | functor (unread) | no, external lock (README) | header-only + our .cpp | Apache-2.0 |
| FAISS | yes, `c_api` subset | maybe nothing | IDSelector in C++, C exposure unread | external mutex (wiki) | CMake + BLAS/OpenMP | MIT |
| RaBitQ-Library | not stated | C wrapper | unread | not stated | CMake, AVX2 floor | Apache-2.0 |
| DiskANN Rust | not stated | cdylib crate + cbindgen | label-filter crate exists | unread | cargo | MIT |
| turbovec | not stated | cdylib crate | id allow-list (landscape) | unread | cargo | MIT |

## 5. How native libraries ship in Java projects

- sqlite-jdbc (`SQLiteJDBCLoader.loadSQLiteNativeLibrary()`, https://raw.githubusercontent.com/xerial/sqlite-jdbc/master/src/main/java/org/sqlite/SQLiteJDBCLoader.java): order is (1) `org.sqlite.lib.path`/`org.sqlite.lib.name`, (2) bundled jar resource extracted and loaded, (3) each `java.library.path` entry, (4) `System.loadLibrary`. Temp dir `org.sqlite.tmpdir` then `java.io.tmpdir`; file name `sqlite-<version>-<uuid>-<libfile>` (random, nothing reused); creates a `.lck` file first, `rw-------` permissions, `deleteOnExit()`, byte-compares the extracted file to the resource, then `System.load(absolute path)`; stale files without a `.lck` are deleted at the next start. The resource directory layout is defined elsewhere (not read).
- Netty `NativeLibraryLoader` (https://github.com/netty/netty/blob/4.2/common/src/main/java/io/netty/util/internal/NativeLibraryLoader.java): tries `java.library.path` first, then resource `META-INF/native/<mapped name>`, extracts to `io.netty.native.workdir` (default `PlatformDependent.tmpdir()`), loads by absolute path, deletes after loading (`io.netty.native.deleteLibAfterLoading`, default true); detects a noexec mount (checks execute bits, tries to set them) and suggests `-Dio.netty.native.workdir`; shaded builds get a mangled JNI name prefix; duplicate resources are compared by SHA-256. netty-tcnative's own specifics were not on that page.
- USearch Java: `System.loadLibrary("usearch")` then jar resource `/usearch-native/<os>-<arch>/libusearch_jni.so`; extraction code (`NativeUtils`) not read.
- jvector 4.0.2: same pattern, extracts to `java.io.tmpdir`, falls back to Java on failure (engine setting text).
- Common failure mode all three share: extraction needs a writable and executable temp dir (noexec tmpfs breaks it), and in a read-only root filesystem container.
- A native-image binary is neither a JVM nor has jars: resources must be added to the image (`resources` in reachability metadata) or the `.so` shipped beside the executable (JNI page: "same directory as the native image"). For FFM the path would be given to `SymbolLookup.libraryLookup(path, arena)`.

## 6. Native crash behavior and mitigations

- Facts read: signal chaining exists so that native code can install handlers without replacing HotSpot's (`libjsig.so`, `LD_PRELOAD` or link `-ljsig`); only needed "if you install handlers after VM creation"; SIGQUIT/SIGTERM/SIGINT/SIGHUP cannot be chained (https://docs.oracle.com/en/java/javase/21/vm/signal-chaining.html). Rust: a panic crossing `extern "C"` aborts the process (reference above).
- NOT sourced this session (general knowledge, treat as UNVERIFIED): a SIGSEGV in native code inside HotSpot normally ends the process through the fatal error handler with an `hs_err_pid<pid>.log`; Java code cannot catch it. The first query of the spike's crash cell records the exit status, signal, and presence of `hs_err` instead of assuming.
- In a native image there is no HotSpot error reporter; behavior of a native fault in a Native Image binary was not read (UNVERIFIED; stage S5 records it).
- Mitigations to test, not to assume: (a) validate pointers and sizes in Java before the downcall, never pass user input as an address; (b) wrap the C boundary: C++ `try/catch` into error codes, Rust `catch_unwind`; (c) child-process isolation: the index lives in a worker process, the engine talks to it over a pipe or Unix domain socket (not a network; costs one IPC round trip per query); (d) engine-level: the native index is a derived structure, the vectors are committed pages (lifecycle section 1, `persistVectorWithLocation` before the delta entry, 11309), so after a crash the index can be rebuilt on reopen as the jvector graph is today (lifecycle section 5, `loadPersistedGraphOrDecidePrefix`). The graph file is written with WAL disabled and certified by a manifest (lifecycle 4561-4640), so a native-library save/load would need the same certification step.

## 7. Does an index SPI exist, and what would it have to cover

Read in this session (source: `engine/src/main/java/com/arcadedb/...` at `a3a5d12457`):

| item | location |
|---|---|
| `INDEX_TYPE { LSM_TREE, FULL_TEXT, LSM_VECTOR, LSM_SPARSE_VECTOR, GEOSPATIAL, HASH }` closed enum | `schema/Schema.java:560-561` |
| `IndexFactory.register(String type, IndexFactoryHandler)`, `createIndex(IndexBuilder)` throws for an unregistered type, `getRegisteredTypes()` | `index/IndexFactory.java:30, 34-41, 45` |
| registration is hard-coded: `indexFactory.register(INDEX_TYPE.LSM_VECTOR.name(), new LSMVectorIndex.LSMVectorIndexFactoryHandler())` | `schema/LocalSchema.java:588` |
| component file registration by extension `LSMVectorIndex.FILE_EXT` | `schema/LocalSchema.java:573` |
| no `ServiceLoader` use in `index/` or `schema/` (only a comment in `schema/trigger/ScriptTriggerExecutor.java:58`) | `git grep ServiceLoader` |
| `interface Index`: `get(Object[])` 42, `get(.., limit)` 47, `put(Object[], RID[])` 55, `remove(Object[])` 62, `remove(.., Identifiable)` 67, `countEntries` 79, `getType` 81, `isUnique` 117, `supportsOrderedIterations` 121 | `index/Index.java:34-131` |
| `interface IndexInternal extends Index`: `build(int, boolean, BuildIndexCallback)` 57, `getMetadata/setMetadata` 133-137, `close` 260, `drop` 262, `getStats` 264, `getComponent` 268, `getFileIds` 274, `scheduleCompaction` 333, `toJSON` 337 | `index/IndexInternal.java:42-341` |
| `class LSMVectorIndex implements Index, IndexInternal` | `index/vector/LSMVectorIndex.java:158` |
| the vector query is NOT on `Index`: `public List<Pair<RID, Float>> findNeighbors(float[] queryVector, int k, int efSearch, int rerankOversample, Set<RID> allowedRIDs, WorkGuard guard)` on the concrete class | `LSMVectorIndex.java:10708-10709` |
| other public vector-facing methods: `warmUp` 1990, `isWarm` 2001, `put` 11204, `putReplay` 11212, `remove` 11909/11915, `removeReplay` 11923, `onAfterCommit` 12033, `flush` 12554, `drop` 12873, `getStats` 12956, `build(...)` 13266/13280/13298, `getDimensions` 13775 | `LSMVectorIndex.java` (public-method grep) |
| files that mention `LSMVectorIndex` outside `index/vector/` include `function/sql/vector/SQLFunctionVectorNeighbors.java`, `query/opencypher/procedures/db/DbIndexVectorQueryNodes.java`, `query/search/VectorLeg.java`, `query/select/SelectVectorBuilder.java`, `SelectExecutor.java`, `index/TypeIndex.java`, `database/TransactionIndexContext.java`, `schema/LocalSchema.java`, `BucketLSMVectorIndexBuilder.java`, `LSMVectorIndexMetadata.java`, `engine/PageManager.java` (30 files by `git grep -l`, I did not read their bodies) | `git grep -l LSMVectorIndex` |

Conclusion from these reads: the plug point that exists is "a new index kind registered by name into `IndexFactory`" and it requires editing the enum and `LocalSchema`. The vector query method is a concrete-class method called from SQL, Cypher and select code paths (call sites not read), so a provider swap behind `LSM_VECTOR` needs either an interface extracted around `findNeighbors` and its call sites or a duplicate set of call sites. There is no discovery SPI.

What a provider interface would have to cover (each from the engine behavior in the lifecycle note, lines from there):

| capability | engine behavior today | needed from a provider |
|---|---|---|
| insert | write persists vector to pages, appends delta entry, never touches graph (11296-11331, lifecycle) | `add(id, float[])` visible to the next search, or the engine keeps its exact delta scan (`mergeWithDeltaScan` 8550-8657) |
| delete | `markDeleted`, tombstone page entry, graph node stays, filtered at query by `LiveVectorBitsFilter` (11927-12010; 9550, 9558) | `remove(id)` or a live-bitset filter on search |
| update | new vector plus tombstone (GC 1365-1366) | remove + add |
| search | `findNeighbors(q, k, efSearch, allowedRIDs, guard)`; allow-list pre-filter plan at selectivity <= 0.2 (9539-9541), graph walk with bits filter (9171-9193) | search(q, k, ef, filter) with an id predicate or bitset; in USearch that is a C callback (upcall) and is not in the Java JNI binding |
| build | from scratch over all live vectors in a ForkJoinPool, progress callbacks, swap under the write lock (3526+, 4220-4230, 4466-4470; `GraphBuildCallback` at `LSMVectorIndex.java:13280`) | bulk build with a thread count and progress hook, cancellable (a `CancellationException` path exists, issue #5872) |
| serialize | graph written through ArcadeDB pages in chunked transactions, WAL off, manifest certification (4561-4640) | save to a file or buffer (USearch `save`/`_buffer`) and a way to store it under the engine's file/replication model; HA treatment unread |
| load | `loadPersistedGraphOrDecidePrefix` (2150+), stale-prefix reuse plus gap queued in the delta (2796-2935) | load/view (mmap) and a way to know which ids it contains |
| memory accounting | heap-percent gates (`rebuildMaxHeapPercent` 90, `deltaCacheMaxHeapPercent` 10), `VectorHeapBudget` class exists (listing only) | bytes used (USearch `usearch_memory_usage`), and a native-memory budget the engine does not have today |
| lifecycle | `close()` flushes, builds below 1000 vectors or defers (12554-12640); `drop()` | explicit free (no Cleaner in USearch Java), idempotent close |
| concurrency | search holds the index read lock through the walk, publish takes the write lock (9488-9646, 4466) | declared thread-safety contract, per the table in 4.6 |
| quantization | NONE, INT8, BINARY, PRODUCT (+ rerank) | a capability flag per quantizer and a rerank path |

## 8. Spike design (document only)

Question: can a native vector index run inside the engine JVM, and inside the GraalVM native image, with acceptable call overhead and safe failure behavior?

Pre-registration: this section is to be pinned as a DECISIONS #240 entry in the study README before any run (per the memory index "Timed study standard"). Pass/fail thresholds below are fixed here and not changed after seeing data.

### 8.1 Arms

| arm | what | JDK |
|---|---|---|
| L (control) | Lucene 10.6.0 plain float HNSW, in-process, pure Java (`KnnFloatVectorField` + `KnnFloatVectorQuery`; exact vectors-format class to be read from the 10.6 javadoc before coding, landscape gaps note section 7) | 25 and 21 |
| U-JNI | USearch Java JNI jar (v2.26.6 fat jar from GitHub Releases), `System.loadLibrary` or jar extraction | 25 and 21 |
| U-FFM | USearch C library called through FFM downcalls, `--enable-native-access=ALL-UNNAMED`, library opened with `SymbolLookup.libraryLookup` | 25 (and 22+); JDK 21 only as a `--enable-preview` sub-run if cheap |
| U-ISO | same C library inside a child JVM or tiny native process, queries over a pipe or Unix domain socket (the isolation mitigation) | 25 |
| E (anchor, no new run) | existing ArcadeDB LSM_VECTOR numbers from DECISIONS (#253 for ratios); do not re-measure | n/a |

Keep `arcadedb.vectorIndex.nativeVectorization` at its default (false) in every arm so jvector's own FFM library is not loaded; one extra cell turns it on beside U-FFM to check that two FFM native stacks coexist (symbol or SIMD-dispatch clash is UNVERIFIED either way).

Parameters matched to the engine defaults for the graph: connectivity (M) 32, build beam (efConstruction) 100, query ef 100 (source: `LSMVectorIndexMetadata` defaults `maxConnections` 32, `beamWidth` 100, `efSearch` 100, lifecycle section 3 and 6). Sweep ef in {50, 100, 200} for the recall-at-ef curve. Metric cosine on the 768-d set, L2 on SIFT (state the metric in the results).

### 8.2 Data

Existing prepared datasets named in the queue: `sift128` 100k and `dbpedia-openai3-768-100000` (queue lines `jvint8r-prep-dbpedia768` and `jvint8r-dry`). Use prefixes of 1,000, 10,000, 100,000 vectors, 1,000 queries each, exact ground truth computed once by a flat scan (the repo's existing GT files if present; otherwise a one-off numpy GT, not a timed step).

### 8.3 Cells and metrics

| id | cell | what is recorded |
|---|---|---|
| S1a | trivial call: `usearch_size` (or `size()` in JNI) 10^7 calls after warmup, single thread | ns/call median and p99 for JNI, FFM default, FFM `critical(false)` and `critical(true)` options |
| S1b | marshaling: per-query cost of copying a d-float query (128 and 768) into a native segment versus passing a heap segment (JDK 22+ option) versus JNI `float[]` | ns/query |
| S2 | single-thread search at n = 1k, 10k, 100k, k = 10, 1,000 queries after 3 passes of warmup | p50, p99, mean latency; recall@10 per ef |
| S3 | build: n = 100k, 1 thread and 4 threads | wall seconds, peak RSS, peak Java heap |
| S4 | memory: after build, RSS (anon split from `/proc/self/status`), heap used, library `memory_usage`; then 3 close-and-rebuild cycles | RSS delta per cycle (leak check) |
| S5 | concurrent insert + query: prefill 10k, then 60 s with 1 writer thread at 50 inserts/s (an agent adds a few vectors per turn) and 4 query threads; run twice per native arm, with and without an external reader-writer lock | query p50/p99, insert latency, exceptions, JVM exit status; read-your-writes: after each insert the same thread queries the inserted vector and it must come back rank 1 |
| S6 | forced native crash in a child JVM (the `CrashingChildJvm` pattern): pass a null/freed handle to `usearch_search`, in U-FFM and U-JNI; and `kill -SEGV` of the child while a query runs | exit code, signal, `hs_err` present, wall time to exit, hang yes/no; then reopen the ArcadeDB database the same process had open and count committed records |
| S6b | U-ISO: same fault in the worker | parent alive, time to restart worker, added IPC latency per query at 10k |
| N1 | native image: toy executable (no engine) built with GraalVM CE 25.0.2 (the engine's pin, `native/pom.xml:132`) on the glibc dynamic build, args `--no-fallback --enable-native-access=ALL-UNNAMED`, metadata `foreign` entries for each downcall descriptor, library beside the binary opened with `libraryLookup`; runs S1a, S2 at 10k, and compares top-10 ids with the JVM arm on 100 queries | build ok, results equal, ns/call |
| N2 | the same toy image built `--static --libc=musl` (as the scratch image is) | expected to fail at library load; record the exact error. This tests the FFM page's "default lookup unsupported in static executables" and musl's no-dlopen rule |
| N3 | `--shared` toy library exposing one `@CEntryPoint` that does an FFM downcall into the USearch library, loaded from `uv run python` with ctypes from a directory laid out like a wheel | works / fails, lookup path used, isolate threads |
| N4 | in-engine coexistence: open an ArcadeDB database (jar on the classpath), build the USearch index from the same vectors inside that JVM, run S2 at 10k, and read the JVM's flags/warnings | no exception, native-access warning behavior, no change in engine open time beyond noise |

Not tested in the spike (listed so nobody reads silence as a pass): noexec or read-only temp dir behavior of jar extraction; Windows and macOS; aarch64; HA replication of an index file; the full engine native image with the library (that is the follow-up gate if N1 and N3 pass).

### 8.4 Pass and fail rules (written before running)

Evidence class: untimed laptop run. Latency numbers are feasibility evidence only; any performance claim needs a timed `ab.py` rerun later (from the memory index: laptop timing via `ab.py` with the timed lock, otherwise hypotheses). Repetitions: 5 runs per cell, median reported with min/max; if an arm-versus-L latency ratio lands in 0.77 to 1.3, extend that cell to 10 runs (memory index "Repetitions scale with the claim").

| rule | PASS | FAIL |
|---|---|---|
| R-call | S1a FFM downcall median <= 100 ns on JDK 25, and (S1a + S1b marshaling) <= 5% of S2 p50 at n = 10k, d = 768 | median > 1 microsecond, or call+marshaling > 20% of S2 p50 at 10k; between is GRAY (report, no decision) |
| R-recall | for both datasets at n = 10k and 100k, some ef <= 200 reaches recall@10 >= 0.95 | none does |
| R-latency | at n = 100k and recall >= 0.95, native p50 <= 2.0 x L p50 on the same dataset | > 2.0 x |
| R-concurrency | S5: zero exceptions, zero JVM aborts, read-your-writes 100%, query p99 with writer <= 3 x the same arm's p99 without writer. If the unlocked arm fails but the locked arm passes, verdict is "needs external lock" (a fact to record, not a fail of the library) | any wrong or missing result, abort, or hang in the locked arm |
| R-memory | S4: RSS growth over 3 cycles <= 5%; RSS minus heap <= 1.5 x `memory_usage` + 100 MB | growth > 5% (leak) |
| R-crash | S6: the crash ends the child process within 5 s (no hang), the database reopens and the committed-record count equals the count committed before the fault, the native index is rebuilt from pages | database fails to open or loses a committed record, or a hang > 30 s. A JVM death on an in-process native fault is the EXPECTED result and is recorded, not scored as a fail |
| R-isolation | S6b: parent survives and has a working worker within 5 s; added IPC latency <= 0.5 ms median at 10k | parent dies, or > 5 ms |
| R-image | N1: image builds and top-10 ids equal the JVM arm on all 100 queries; N3 loads and returns the same ids | N1 fails to build or differs |
| R-static | N2: recorded only (expected FAIL). If it passes, that is a surprise and gets a note | n/a |

Overall verdict rules: "feasible in the JVM" needs R-call, R-recall, R-latency, R-concurrency (locked or unlocked), R-memory, R-crash all PASS on JDK 25. "feasible in the native image" additionally needs R-image PASS; the amd64 scratch image is a separate gate and stays "not feasible with a loadable library" if N2 fails as predicted (musl, no dlopen). GRAY on any rule means the verdict for that rule is "not decided", never rounded up.

### 8.5 Host, memory, process

- Host: laptop, cores 8 to 13, untimed (per the user). Note for the reader: `CORES.md` maps 8 to 11 to E-cores and 12 to 15 to LP-E cores, so cores 12 and 13 are a different core type from 8 to 11; run S5 with the four query threads and writer on 8 to 11 and the harness thread on 12, and record `taskset` per run. Cores 0 to 3 are the user's, 6 and 7 the timed pair; do not touch them. A `MEASURE 1` job holds the laptop alone (CORES.md exception text for `exact-scan-micro-*`).
- Memory cap: JVM `-Xms2g -Xmx4g` plus `-XX:MaxDirectMemorySize=1g`; whole job under `systemd-run --user --scope -p MemoryMax=10G` (queue declares 10 GB); 100k x 768 fp32 is about 307 MB of raw floats (100000 x 768 x 4 bytes), so the native index fits easily; the cap exists to catch leaks. I did not read `tools/measure_queue.sh`, so whether it enforces `JOB_MEM_GB` itself must be checked before queueing.
- JDK: 25 with compact headers for all timed-looking cells (per the memory index "User runs JDK 25"), JDK 21 for the U-JNI and L arms as a verification pass (memory index "Verify on both JDKs").
- Before queueing: create the directory below with `run_all.sh` and `logs/`, `bash -n` it, run the smallest-scale smoke on the real artifact (the actual `libusearch` build, not a laptop stand-in), write a `PINS` file with the USearch release and sha256 of the library, the Lucene version, GraalVM 25.0.2, JDK build ids, then make sure the queue file ends with a newline (memory index "Queue files need a final newline").

### 8.6 Exact `MEASURE-QUEUE.txt` line (NOT added)

Format read from the queue header: `name | MEASURE | NEED_GB | JOB_MEM_GB | HEAVY_CPUS | command | after=... | pins=...`. `after=timed-deciding` follows the existing `MEASURE 1` lines and the memory-index warning that a `MEASURE 1` job without it can deadlock behind the timed lock. The command contains no pipe character.

```
native-vec-feas | 1 | 12 | 10 | 8-13 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-vector-feasibility-20261107 && bash run_all.sh > logs/run_all.out 2>&1 | after=timed-deciding | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-vector-feasibility-20261107/PINS
```

The directory `repros/native-vector-feasibility-20261107` does not exist yet; the line must not be queued until it does and its smoke has passed.

## 9. Still unverified

- JDK 25 default for `--illegal-native-access` (JEP 472 page stops at 24); whether FFM `libraryLookup` + noexec behaves like the JNI extractors.
- HotSpot behavior on SIGSEGV in a native frame and the `hs_err` contract (no source fetched), and Native Image's behavior on a native fault.
- Whether `--static --libc=musl` implies `-H:+StaticExecutable`; how to bind a build-time-linked C library through FFM in that image; JNI static linking flags.
- Behavior of a `--shared` GraalVM library that itself calls another native library (our wheel case).
- USearch: CMake build specifics, whether a prebuilt C shared library is in releases, key width (`usearch_key_t`), real mixed add+search safety (docs disagree), ABI stability.
- hnswlib header API names and the filter functor (from memory, not read). FAISS C API: RaBitQ/HNSW-remove/selector exposure and error convention. RaBitQ-Library: C++ standard, thread safety, shared target. DiskANN and turbovec crate-types and any stable API.
- Lucene: Java minimum for 10.6 (SYSTEM_REQUIREMENTS.md URL on `main` returned 404), the BBQ/HNSW format class in 10.6.
- Whether jvector's native provider works in the engine's native image; what produces the two `foreign` downcall descriptors already in the metadata file.
- The call sites of `findNeighbors` and the body of `VectorHeapBudget`.
- The engine's `--release` level (not read), relevant to a Java 22+ provider class.

## 10. Sources fetched this session

- https://openjdk.org/jeps/454, https://openjdk.org/jeps/472, https://openjdk.org/jeps/508
- https://www.graalvm.org/latest/reference-manual/native-image/native-code-interoperability/ffm-api/ (the `/foreign-interface/` URL only redirects)
- https://www.graalvm.org/latest/reference-manual/native-image/dynamic-features/JNI/
- https://www.graalvm.org/latest/reference-manual/native-image/guides/build-static-executables/
- https://www.graalvm.org/latest/reference-manual/native-image/guides/build-native-shared-library/
- https://openwall.com/lists/musl/2021/09/24/6 (via search digest), https://openwall.com/lists/musl/2017/06/10/4
- https://softwaremill.com/welcome-to-panama/ and https://bugs.openjdk.org/browse/JDK-8318645 (search snippets only)
- https://github.com/unum-cloud/usearch/tree/main/java, https://raw.githubusercontent.com/unum-cloud/usearch/main/c/usearch.h, https://raw.githubusercontent.com/unum-cloud/usearch/main/java/cloud/unum/usearch/Index.java, https://raw.githubusercontent.com/unum-cloud/usearch/main/include/usearch/index_plugins.hpp (first 100k chars only)
- https://raw.githubusercontent.com/xerial/sqlite-jdbc/master/src/main/java/org/sqlite/SQLiteJDBCLoader.java
- https://github.com/netty/netty/blob/4.2/common/src/main/java/io/netty/util/internal/NativeLibraryLoader.java
- https://github.com/facebookresearch/faiss/tree/main/c_api, https://github.com/VectorDB-NTU/RaBitQ-Library, https://github.com/microsoft/DiskANN, https://raw.githubusercontent.com/RyanCodrai/turbovec/main/Cargo.toml
- https://raw.githubusercontent.com/mozilla/cbindgen/master/docs.md, https://doc.rust-lang.org/reference/items/functions.html
- https://docs.oracle.com/en/java/javase/21/vm/signal-chaining.html
- Earlier private notes (not re-fetched): `research/engine-vector-lifecycle-20261107.md`, `research/vector-libraries-quantizers-landscape-20261107.md`, `research/vector-libraries-gaps-20261107.md`, `VECTOR-PROGRAM.md`.
