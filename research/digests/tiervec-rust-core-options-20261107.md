# tiervec: Rust core options (research, 2026-11-07)

Scope: survey of Rust vector-search options, how a Rust library is consumed from Java and from GraalVM native images, and how it would reach the Python bindings. Desk research only, no code was run. Every claim below carries a link.

Method and legend. Pages were read with WebFetch, which returns a model-written summary of the page, so figures are as that summary reported them. Tags on each source:

- (opened) the page was fetched in this session.
- (search only) the claim comes from a web search result summary and the page itself was not opened. Treat as a lead, not a verified fact.
- (not checked) not looked at within the call cap.

Context from the task, not from the web: tiervec is a Java index (exact tail, sealed HNSW segments, optional IVF tier, scalar twin of every SIMD kernel). It must run in-process in ArcadeDB on the JVM and in a GraalVM native image. The engine owns transactions and persistence. The Java graph measures about 1.25 to 1.9x the p50 of hnswlib and FAISS HNSW. The official ArcadeDB native server image is static musl and cannot load a shared library at run time. Python bindings already ship per-platform wheels.

## Part 1: Rust vector index options

### Qdrant (the segment and HNSW code)

- License Apache-2.0, and it is a server (REST and gRPC clients). The README also mentions a separate in-process variant called Qdrant Edge. ([repo page](https://github.com/qdrant/qdrant), opened)
- Latest release v1.20.0, published 2026-10-22. ([GitHub API](https://api.github.com/repos/qdrant/qdrant/releases/latest), opened)
- Segments: each segment has its own vector storage, payload storage, indexes and an ID mapper. Segments are appendable or non-appendable. Appendable ones support add, delete and query. Non-appendable ones support read and delete only. ([storage docs](https://qdrant.tech/documentation/concepts/storage/), opened)
- Writes go to a write-ahead log first, and each segment tracks a version per point. A change with a lower sequence number than the point's version is ignored, which makes WAL replay safe. ([storage docs](https://qdrant.tech/documentation/concepts/storage/), opened)
- Filtering: filter-aware extra HNSW edges are added only if the payload indexes exist when the HNSW index is built, so a later payload index needs an HNSW rebuild. ([indexing docs](https://qdrant.tech/documentation/concepts/indexing/), opened, first 100000 characters only)
- Quantization: scalar int8 (v1.1.0+), binary (v1.5.0+, with 2-bit and 1.5-bit from v1.15.0), product quantization (v1.2.0+), and a rotation-based "TurboQuant" with 8, 4, 2, 1.5 and 1 bit encodings (v1.18.0+). Original vectors are kept next to quantized ones for rescoring. The page calls product quantization slower than scalar because its distance computation is not SIMD-friendly. ([quantization docs](https://qdrant.tech/documentation/guides/quantization/), opened)
- Not verified: how deletes are tracked inside a segment (the storage page does not cover it), whether insert can run concurrently with search inside one appendable segment, whether the `segment` code can be consumed as a library crate, and where the index code sits in the tree (the repo page only shows `src` and `lib` at top level).
- Observation, not verified in code: the appendable and non-appendable split looks like tiervec's tail plus sealed segments. Qdrant's design is a full server with its own WAL and storage, which overlaps with what the ArcadeDB engine owns.

### Lance and LanceDB (Rust core)

- Apache-2.0. The repo now shows as `lance-format/lance` under the lancedb link. It is a library (file and table format), with a Rust core, Python bindings through PyO3 and Java bindings through JNI. ([repo page](https://github.com/lancedb/lance), opened)
- Latest release v14.0.2, published 2026-10-29. ([GitHub API](https://api.github.com/repos/lance-format/lance/releases/latest), opened)
- Index types in the Rust index enum include IVF_PQ, IVF_HNSW_SQ, IVF_RQ, IVF_HNSW_FLAT and IVF_HNSW_PQ. ([lance-index source on docs.rs](https://docs.rs/lance-index/4.0.0/src/lance_index/lib.rs.html), search only)
- LanceDB docs describe IVF_PQ as the default and IVF_RQ (RaBitQ, 1 bit per dimension, dimension divisible by 8) as the aggressive compression option. ([quantization docs](https://docs.lancedb.com/indexing/quantization.md), search only)
- The same docs say HNSW-backed IVF indexes can show higher latency variance in filtered workloads. ([vector index docs](https://docs.lancedb.com/indexing/vector-index.md), search only)
- Not verified: deletion model, concurrent write semantics, allow-list filtering at the index level, whether the vector index can be used without Lance's own table and file format. The README calls Lance a lakehouse format, so persistence is owned by Lance, which conflicts with engine-owned persistence (inference).

### usearch (C++ core, Rust crate)

- Apache-2.0, a library described as a single C++11 header library. Bindings listed include C++, Python, C, Java, JavaScript, Rust, Go and Swift. ([repo page](https://github.com/unum-cloud/usearch), opened)
- Crate version 2.26.6, version record dated 2026-10-25, crate record updated 2026-10-31, about 1.68 million downloads. ([crates.io API](https://crates.io/api/v1/crates/usearch), opened)
- Remove and concurrent add are supported. Scalar types include f16, bf16, i8, u8 and others, plus single-bit b1x8 for binary metrics. Save, load and memory-mapped view are supported. ([repo page](https://github.com/unum-cloud/usearch), opened)
- Filtered search with a predicate is marked supported in C++, C, Rust and Swift, and unsupported in Python, Java, JavaScript and Go. So the Java binding of usearch cannot filter. ([repo page](https://github.com/unum-cloud/usearch), opened)
- Not verified: how remove is implemented (tombstones or relinking), behavior of mixed add, remove and search under load, no PQ or IVF tier is mentioned, no segment concept (one index), build requirements of the Rust crate beyond it being a wrapper of the C++ code (not checked).

### hnsw_rs

- Dual licensed Apache-2.0 or MIT. Crate 0.3.5, updated 2026-10-09, about 1.34 million downloads. ([crates.io API](https://crates.io/api/v1/crates/hnsw_rs), opened)
- Parallel insertion and parallel search are supported. Filtering works as an allow-list (sorted ID vector) or a predicate applied during search, with a `Filterable` trait for other types. Deletion is not mentioned. Dump and reload use its own `hnswio` module, memory mapping works on the data but not on the graph. No quantization is mentioned. ([repo page](https://github.com/jean-pierreBoth/hnswlib-rs), opened)
- Not verified: whether a delete or tombstone path exists, behavior of insert concurrent with search.

### instant-distance

- The repo page says it was archived by its owner on Jul 23, 2026, and is read-only. License shown as Apache-2.0 with MIT badges. The example builds the index once. Insert, delete, filtering, quantization and serialization are not mentioned. ([repo page](https://github.com/instant-labs/instant-distance), opened)
- Not a candidate: archived and, from the example, build-once.

### arroy and hannoy (Meilisearch lineage, LMDB storage)

- arroy: MIT, crate 0.9.0 updated 2026-10-22. It uses random projection trees, not HNSW, on LMDB. The README lists incremental updates and query-time filtering as features, but does not describe deletion or candidate-set filtering, and says Hamming distance is unsupported. ([repo page](https://github.com/meilisearch/arroy), opened; [crates.io API](https://crates.io/api/v1/crates/arroy), opened)
- hannoy: MIT, crate 0.3.0 updated 2026-10-22, repo `nnethercott/hannoy`. It is HNSW on LMDB, based on arroy, with Python bindings. It lists dynamic insertions and deletions without full re-indexing, and multithreaded builds with rayon. Candidate-bitmap filtering is not mentioned, binary or scalar quantization is not described, and the README gives no benchmark numbers. ([repo page](https://github.com/nnethercott/hannoy), opened; [crates.io API](https://crates.io/api/v1/crates/hannoy), opened)
- Both are tied to LMDB for storage, which conflicts with engine-owned persistence (inference).

### hora

- Apache-2.0. Algorithms listed: HNSW, SSG, PQ-IVF, brute force, and an RPT index marked work in progress. The README install example shows version 0.1.1, the roadmap has unchecked items including mmap, and the page shows 65 commits. Last commit date and deletion or filtering support were not visible. ([repo page](https://github.com/hora-search/hora), opened)
- Maintenance status is not verified, so I do not rely on it.

### Not surveyed

Other Rust vector projects (for example Rust code inside database extensions, or bindings of FAISS) were not checked within the call cap.

## Part 2: consuming a Rust library from Java

### FFM API, jextract, JNI

- The FFM API became final in JDK 22 (JEP 454), after previews in JDK 19, 20 and 21. ([JEP 454](https://openjdk.org/jeps/454), opened)
- Restricted methods such as `Linker::downcallHandle` and `MemorySegment::reinterpret` warn by default. `--enable-native-access=M` (or `ALL-UNNAMED`, or the `Enable-Native-Access` manifest attribute) allows them, and the JEP says a future release will likely require it. ([JEP 454](https://openjdk.org/jeps/454), opened)
- jextract generates Java bindings from native header files and depends on the FFM API. The download page lists build 25-jextract+2-4 for JDK 25, dated 2025/11/25. I did not check for a later build, and the page may have been served from a cache. ([jextract page](https://jdk.java.net/jextract/), opened; [JEP 454](https://openjdk.org/jeps/454), opened)
- JNI route from Rust: the `jni` crate is at 0.22.4, updated 2026-03-16, MIT OR Apache-2.0, about 237.8 million downloads. ([crates.io API](https://crates.io/api/v1/crates/jni), opened)
- Not verified: header generation from Rust (for example cbindgen feeding jextract), and panic behavior across the C boundary.

### Per-platform native libraries inside jars

- sqlite-jdbc (xerial): the main jar bundles native libraries for Windows, macOS and Linux, and the driver extracts the matching one to the OS temp folder at load time. Since 3.53.0.0 it also publishes classifier jars (`without-natives`, `natives-all`, per-OS). Its platform table lists glibc and musl Linux. For GraalVM native images the library is embedded and extracted from the temp folder at run time by default, with a build property to export it earlier. License Apache-2.0 and BSD-2-Clause, latest release 3.54.1.0. ([repo page](https://github.com/xerial/sqlite-jdbc), opened)
- rocksdbjni: the RocksDB Java release notes describe a build that produces one jar per platform plus a combined jar, covering Linux 32-bit and 64-bit (glibc and musl) and macOS, built in Docker containers. How the library is loaded at run time is not on that page. ([RELEASE.md](https://github.com/facebook/rocksdb/blob/main/java/RELEASE.md), opened)
- Elasticsearch: a native C++ SIMD vector kernel library (simdvec) called from Java through Panama. The post for an earlier stage says the Java shim ran only on aarch64 with a fallback elsewhere. ([FFM post](https://www.elastic.co/search-labs/blog/vector-similarity-computations-ludicrous-speed), opened; [simdvec post](https://www.elastic.co/search-labs/blog/elasticsearch-vector-search-simdvec-engine), search only)
- Lucene: mailing-list posts describe a native-code experiment about 10% faster on 1M 1536-dimension float vectors, and say a HotSpot bug blocked off-heap MemorySegment float scoring at that time. I did not open them and did not verify whether Lucene ships any native library. ([thread 1](https://go.mail-archive.com/dev@lucene.apache.org/msg317931.html), search only; [thread 2](https://mail-archive.com/dev@lucene.apache.org/msg317932.html), search only)

### Cost of a downcall and the critical option

- I did not find a published downcall measurement with a stated JDK version. The closest is Elastic's report of roughly 6x for a signed-byte dot product against the Panama Vector API, which it says includes foreign-call overhead. The post gives no JDK version, hardware or JMH table. ([FFM post](https://www.elastic.co/search-labs/blog/vector-similarity-computations-ludicrous-speed), opened)
- A blog claims FFM reaches about 4 to 5x JNI throughput for small functions. The search tool could not confirm it against the JEP, so treat it as unverified. ([blog](https://www.resumelens.org/blog/java/java-project-panama), search only)
- Critical downcalls: a Panama mailing-list thread has Maurizio Cimadamore advising to use `critical()` only where a profiler shows a short native call is a bottleneck. A JDK issue adds a variant that lets critical calls take heap segments, and notes extra overhead for allowing heap access. ([panama-dev thread](https://mail.openjdk.org/pipermail/panama-dev/2024-January/020222.html), search only; [JDK-8318645](https://bugs.openjdk.org/browse/JDK-8318645), search only)
- GraalVM's FFM page lists `critical` (with `allowHeapAccess`) and `captureCallState` as linker options registrable for native images. ([GraalVM FFM page](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api), opened)

### Memory ownership across the boundary

- A MemorySegment's lifetime comes from its arena. Global never frees, auto frees after GC finds it unreachable, confined frees at close and allows one thread, shared allows several threads and any thread can close it. ([JEP 454](https://openjdk.org/jeps/454), opened)
- In a native image, native MemorySegments cannot be placed in the image heap, and downcall stubs cannot generally be created in static initializers because addresses would be frozen. ([GraalVM FFM page](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api), opened)
- Unknown and to be read from ArcadeDB's code: whether the engine's page buffers are on-heap arrays or off-heap memory. That decides whether Rust can read engine-owned bytes without a copy.

## Part 3: GraalVM native image and Rust

- FFM support is enabled by default starting with GraalVM 25, and can be turned off with `-H:-ForeignAPISupport` plus `-H:+UnlockExperimentalVMOptions`. Supported platforms listed: Linux/x64, Windows/x64, macOS/AArch64, Linux/AArch64. ([GraalVM FFM page](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api), opened)
- Downcalls must be registered at build time in the `foreign` section of `reachability-metadata.json` (return and parameter types), or through a custom Feature calling `RuntimeForeignAccess.registerForDowncall`. The Tracing Agent can generate entries. ([GraalVM FFM page](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api), opened)
- `SymbolLookup.loaderLookup()` and `libraryLookup()` are supported, and `Linker.defaultLookup()` is not supported in static executables built with `-H:+StaticExecutable`. The page says nothing about musl and does not state prerequisites for `libraryLookup`. ([GraalVM FFM page](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api), opened)
- The page is the GraalVM for JDK 25 reference and does not separate Community Edition from Oracle GraalVM, so I could not confirm what CE 25 specifically supports. An earlier JDK 25 early-access snapshot described FFM as experimental with upcalls on x64 Linux only, which the current page supersedes. ([search result listing](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api), search only)
- Static musl: `--static --libc=musl` builds a fully static executable (Linux x64 prerequisite, Oracle-recommended musl toolchain 1.2.5). Static linking against glibc is unsupported. The page does not mention `dlopen` in static executables. ([static executables guide](https://www.graalvm.org/latest/reference-manual/native-image/guides/build-static-executables/), opened)
- JNI in native images: `System.loadLibrary` loads a shared object, searching the image's directory first, and the call wrapper finds JNI-mangled symbols among loaded libraries, or `RegisterNatives` supplies addresses. The page does not cover statically linked JNI libraries (no `JNI_OnLoad_<lib>`, no linker flags). ([JNI page](https://www.graalvm.org/latest/reference-manual/native-image/dynamic-features/JNI/), opened)
- Native Image's own C interop: `@CLibrary` marks an external native library to link into the image, with a `requireStatic` attribute (since 19.1.0). The javadoc does not say how static libraries are located, and the interoperability overview page does not cover `@CFunction`, `@CLibrary` or any linker flag. ([CLibrary javadoc](https://www.graalvm.org/sdk/javadoc/org/graalvm/nativeimage/c/function/CLibrary.html), opened; [interop overview](https://www.graalvm.org/latest/reference-manual/native-image/native-code-interoperability/), opened)
- Not verified: `-H:CLibraryPath`, `-H:NativeLinkerOption` and `--native-compiler-options` as the way to pass a Rust staticlib, whether a Rust `x86_64-unknown-linux-musl` staticlib links cleanly with GraalVM's musl toolchain, and whether an FFM downcall can reach a statically linked symbol at all.

What this means for the static musl image, with sources above:

1. `libraryLookup` needs a shared library to load, and the official image cannot load one (task context). The FFM page gives no static-executable guidance for it.
2. `defaultLookup` is documented as unsupported in static executables.
3. The remaining documented mechanisms are `@CLibrary(requireStatic = true)` with Native Image's own C function binding, or statically linked JNI. Neither is verified here for a Rust staticlib. `@CLibrary` is a GraalVM SDK annotation, so it would not run on a plain JVM (inference), which suggests two binding layers.

## Part 4: Python through PyO3 and maturin

- maturin builds and publishes Python packages from Rust, supports PyO3, cffi and uniffi bindings, builds for Windows, Linux, macOS and FreeBSD, and assigns manylinux tags by re-implementing auditwheel (it recommends manylinux2014 as the minimum). The page does not cover musllinux, abi3 or cross-compilation. ([maturin docs](https://www.maturin.rs/), opened)
- Real example: LanceDB's Python package uses `build-backend = "maturin"` (maturin 1.10 or newer) with module name `lancedb._lancedb`, and its Rust crate is a `cdylib` using PyO3 0.29 with the `abi3-py310` feature. ([pyproject.toml](https://raw.githubusercontent.com/lancedb/lancedb/main/python/pyproject.toml), opened; [Cargo.toml](https://raw.githubusercontent.com/lancedb/lancedb/main/python/Cargo.toml), opened)
- Fit with our bindings (inference): the ArcadeDB engine, and so tiervec, runs inside the JVM. A PyO3 module would only matter if Python code needs the Rust index outside the JVM. If the Rust library is called from the JVM by FFM, the wheel only has to carry the shared library per platform, as the Java jars above do.

## Options for tiervec

### (a) Stay Java

- Verified: Elastic reports a native dot-product kernel about 6x faster than the Panama Vector API for signed bytes, including call overhead, but gives no JDK, hardware or table. ([FFM post](https://www.elastic.co/search-labs/blog/vector-similarity-computations-ludicrous-speed)) A Lucene thread reports about 10% for a native float experiment. ([thread](https://mail-archive.com/dev@lucene.apache.org/msg317932.html), search only) Neither number says how much of our 1.25 to 1.9x p50 gap is kernels versus graph layout and memory behavior.
- Unknown: the split of that gap, and whether the Vector API gap seen for bytes also applies to our fp32 kernels.

### (b) Rust core with FFM bindings for the JVM and PyO3 for Python, Java kept as default and oracle

- Verified: FFM is final in JDK 22 and GraalVM 25 enables FFM by default on four platforms, with build-time downcall registration. ([JEP 454](https://openjdk.org/jeps/454), [GraalVM FFM page](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api)) Jars with per-platform natives including musl are an existing pattern. ([sqlite-jdbc](https://github.com/xerial/sqlite-jdbc), [rocksdbjni notes](https://github.com/facebook/rocksdb/blob/main/java/RELEASE.md)) maturin and PyO3 ship real vector-database wheels. ([LanceDB Cargo.toml](https://raw.githubusercontent.com/lancedb/lancedb/main/python/Cargo.toml))
- Verified blockers for the static musl image: `defaultLookup` is unsupported in static executables, and a shared library cannot be loaded there. ([GraalVM FFM page](https://www.graalvm.org/jdk25/reference-manual/native-image/native-code-interoperability/ffm-api), [static guide](https://www.graalvm.org/latest/reference-manual/native-image/guides/build-static-executables/)) sqlite-jdbc's native-image path extracts a library to a temp folder, which also needs dynamic loading. ([sqlite-jdbc](https://github.com/xerial/sqlite-jdbc))
- Unknown: whether a Rust staticlib links into that image (linker flags, musl compatibility), whether FFM can call a statically linked symbol, the downcall cost for our batch sizes (no published figure found), buffer ownership with the engine, and cbindgen or panic handling. Python: PyO3 is only needed if Python must reach the index outside the JVM.

### (c) Adopt an existing Rust engine through FFM

- Verified facts per candidate: Qdrant is a server with its own WAL and segments, Apache-2.0, with quantization (scalar, binary, PQ, TurboQuant). ([README](https://github.com/qdrant/qdrant), [storage docs](https://qdrant.tech/documentation/concepts/storage/), [quantization docs](https://qdrant.tech/documentation/guides/quantization/)) Lance is a library but owns a table and file format. ([README](https://github.com/lancedb/lance)) usearch is a C++ library with a Rust crate, Java binding without filtering, and f16, i8 and b1x8. ([README](https://github.com/unum-cloud/usearch)) hnsw_rs has parallel insert and allow-list filtering but no stated delete or quantization. ([README](https://github.com/jean-pierreBoth/hnswlib-rs)) hannoy and arroy depend on LMDB. ([hannoy](https://github.com/nnethercott/hannoy), [arroy](https://github.com/meilisearch/arroy)) instant-distance is archived. ([repo](https://github.com/instant-labs/instant-distance))
- Integration problem seen across the list: persistence and transactions sit with the library in Lance, hannoy, arroy and Qdrant, while ArcadeDB's engine must own them. I found none that states a pluggable storage interface.
- Unknown: whether any candidate can run with caller-owned storage and callbacks, delete and tombstone behavior (usearch, hnsw_rs, hannoy), whether Qdrant's internal crates are usable as a library, and every static musl linking question from option (b).

## What was not verified

- A published downcall measurement with its JDK version (none found).
- CE-specific support for FFM in GraalVM 25, and the linker flags for static libraries (docs fetched did not cover them).
- Whether a Rust staticlib links into a GraalVM static musl image, and whether FFM can reach statically linked symbols.
- Qdrant internals (delete tracking, library use of its crates), Lance deletion and filtering, usearch remove semantics, hnsw_rs deletion.
- Anything marked "search only" above, and last-commit dates for repos where the fetch showed none (hora, hnsw_rs, usearch, arroy, hannoy repo pages).
