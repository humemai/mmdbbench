# jvector native SIMD provider: platforms and what our native wheels use (2026-10-30)

Sources: datastax/jvector main (4f13ff42e, 2026-10-19, 4.0.3-SNAPSHOT; open PR #772 only renames the next release to 4.1.0), release 4.0.2 (2026-10-19), the 4.0.2 jar in `~/.m2` (`unzip -l`, no download), ArcadeData/arcadedb-python `origin/main` (`native/`), ArcadeData/arcadedb `VectorApiSupport.java` and PR #10077.

## What jvector ships
- Jar 4.0.2 entries: `META-INF/versions/22/libjvector-x86_64.so` (111480 B) and `META-INF/versions/22/libjvector-aarch64.so` (145912 B). Nothing for macOS (`.dylib`) or Windows (`.dll`).
- So the premise "x86-64 only" is wrong for the jar: Linux aarch64 is shipped too. README in `jvector-native/src/main/native/`: "Currently enabled on Linux x86-64 (SSE4.2, AVX2, AVX-512) and Linux AArch64 (NEON, SVE, SVE2). Windows and macOS are not yet supported." The aarch64 library is cross-compiled from x86-64 (`aarch64-cross.ini`, `build_native_lib.sh release true`). CI has an arm64 job (`unit-tests-arm64.yaml`, ubuntu-24.04-arm, Neoverse-N1, NEON only; SVE kernels are not run on hardware there). SVE/SVE2 need Clang 22 or GCC.
- Highway dispatch on x86 per the README is SSE4.2, AVX2, AVX-512 (our `nm` on the laptop: avx2, avx3, avx3_dl, avx3_spr).
- `LibraryLoader.resourceNameForArch()` returns only `/libjvector-aarch64.so` or `/libjvector-x86_64.so`; any other OS gets the same `.so` name, so loading fails.
- Releases: 4.0.2 (2026-10-19) made native the default on Java 22+ (#750, #751). No release or PR mentions macOS or Windows native libraries. Issues/PRs found on the native path: #771 (ours, open: native 25% slower than Panama at 128-d on AVX2; r-devulap: "not expected, will need to debug"), #709 (int8 support, open, r-devulap; the ARM SVE/NEON i8 work), #750/#751 (default switch, closed), #753 (missing kernels, closed), #762/#763 (native build docs, closed), #774 (JEP 498 warning, open). No issue asks for macOS or Windows.

## Fallback when the library is absent (JVM)
`VectorizationProvider.lookup`: forced property first; else Java 20+ with `jdk.incubator.vector` readable: try `NativeVectorizationProvider` (Java 22+, needs the library, ABI check; throws `UnsupportedOperationException` if the library is missing), then `PanamaVectorizationProvider`, then `DefaultVectorizationProvider` (scalar, `ArrayVectorFloat`) if the module is missing, the species is too small, or the locale bug applies.

## Our native image
- Built with `-H:-VectorAPISupport` (until a GraalVM CE release has oracle/graal#14786). Panama in the image would run the incubator's lane-by-lane Java code: ArcadeData/arcadedb#10072 measured 178 s vs 6.5 s graph build on macOS aarch64.
- ArcadeDB `VectorApiSupport.configureJVectorProvider()` (PR #10077, 26.11.1): in any native image (`org.graalvm.nativeimage.imagecode` set) it sets `jvector.vectorization_provider=default` unless the property is already set. Our `ArcadeNative` sets it only from the env var `ARCADEDB_VECTOR_PROVIDER` (comment there says "unset: jvector chooses", which is not what happens with the engine's override).
- Evidence in our notes: 410 `arcadedb_n_diag` results report `DefaultVectorizationProvider`, `DefaultVectorUtilSupport`, `isa: null` (`vector_module: true` in all 533). No diag shows `NativeVectorizationProvider`.
- Consequence: the provider is the scalar `DefaultVectorizationProvider` on every platform by default, including Linux x86-64, even though the wheel carries `libjvector-x86_64.so`. Highway is used only when `ARCADEDB_VECTOR_PROVIDER=native` is set (not verified in this task, no run). The native-image.properties force-inline filters target exactly this scalar path (`DefaultVectorUtilSupport`, `ArrayVectorFloat`).
- Our `build-image.sh` copies the library only when `uname -m` is x86_64, so the Linux aarch64 wheel ships no `libjvector-aarch64.so` although the jar has one (gap on our side; the 4.0.2 jar's aarch64 library would be usable for Linux aarch64 once we choose to A/B it).

## Per platform (our native wheels)
| platform | jvector library in 4.0.2 jar | in our wheel | distances in our native wheel |
|---|---|---|---|
| Linux x86-64 | yes | yes (`libjvector-x86_64.so`) | scalar by default; Highway only with `ARCADEDB_VECTOR_PROVIDER=native` |
| Linux aarch64 | yes (`.so`, NEON/SVE/SVE2) | no (build script skips it) | scalar |
| macOS arm64 | no | no | scalar (Default provider) |
| Windows x86-64 | no | no | scalar (Default provider) |

Answer to (3): yes, macOS, Windows and Linux aarch64 native wheels compute distances with the plain scalar `DefaultVectorUtilSupport` loops (force-inlined), by the engine's native-image override, independent of the missing libraries. The Linux x86-64 wheel does too unless the env var is set.

## Caveats
- Not run: no image was started to confirm the Linux x86-64 provider with and without `ARCADEDB_VECTOR_PROVIDER`; the conclusion rests on source and 410 prior diag outputs.
- Posting value: low to medium. Native is slower than Panama at 128-d on AVX2 (#771) and the engine forces scalar in images, so macOS/Windows libraries would not change our wheels without further work. A question on plans is cheap; the draft asks only about macOS arm64 and Windows x86-64.
