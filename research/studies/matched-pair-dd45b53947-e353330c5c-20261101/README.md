# Matched dev pair: bindings dd45b53947 + engine e353330c5c (2026-11-01)

Scripts only, written 2026-11-01 and not run. They run through the heavy lane (`QUEUE-LINES.txt`).

## What is built

| wheel | package | bindings | engine | output |
|---|---|---|---|---|
| native | `arcadedb` 26.11.1.dev0 | ArcadeData/arcadedb-python `dd45b539473b74e66baaf447ee89ece68c79ee65`, `git archive` | ArcadeData/arcadedb `e353330c5c802419c58aa6590c0ac45a997caa51` (26.11.1-SNAPSHOT) | `$BUILD_SCRATCH/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`, marker `04.done` |
| JVM | `arcadedb-jvm` 26.11.1.dev0 | the same archive | engine jars from `$BUILD_SCRATCH/jars-e353330c5c/arcadedb-lib` (`JAR_LIB_DIR`, third argument of `scripts/build.sh`) | `$BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`, marker `06.done` |

The assembled pair directory is `$BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c/` (`native/`, `jvm/`, `jvm-e353330c5c/` = the same JVM file, `SHA256SUMS`, `SOURCE.txt` with tree hashes), marker `07.done`. The previous pair (`native-e353330c5c`, `merged-wheels-4d012f3114`, `merged-wheels-pair-4d012f3114-e353330c5c`) is not touched.

The native image is built with GraalVM CE 25.4.4.1.1 (the pin of `scripts/select_native_matrix.py`) in the `quay.io/pypa/manylinux_2_28_x86_64` container through the repo's own `native/scripts/build-image.sh`, which is now `-O3` (the previous native wheel was `-O2`). `-march=compatibility`, as before.

## Why

DECISIONS #226 item 5 (`../../DECISIONS.md`): rebuild the matched pair once after the 26.11.1 bindings changes landed, then re-run only the studies whose conclusions are close or that feed single-row docs numbers (which-package ab2, result-transport `first()`). This pair carries bindings #147 (shorter `first()` call path), #152 (decode hook skipped when a reply has no tagged value), #154 (Highway default vector provider), #156 (`diag()` provider), #160 (`-O3` native image, #227) and #163 (native `build_graph_now()` rebuilds an existing graph), on the same engine as every study pin.

## Bindings commits, `git log --oneline 4d012f3114..dd45b53947` (14)

Changing `src/`, `native/` or `scripts/`:

| commit | change | files |
|---|---|---|
| dd45b53 | native: `build_graph_now()` rebuilds an existing vector graph (#163) | `native/src/main/java/org/humemai/nativelib/NativeExtras.java`, `src/arcadedb/_native/schema_objects.py` |
| 062e816 | native: build the image at -O3 (#159) (#160) | `native/pom.xml`, `native/scripts/build-image.sh`, `native/wheel/build_wheel.py` |
| 9d51a9f | docs: native image build takes 5 to 30 minutes (#157) (#158) | `scripts/select_native_matrix.py` (docstring only) |
| fa8ad02 | native: `diag()` reads jvector's provider through the engine (#155) (#156) | `native/.../ArcadeNative.java` |
| cd6f2e3 | native: Highway is the default vector provider where the wheel ships its library (#154) | `src/arcadedb/_native/lib.py` |
| 502421e | native: shorter Python call path for a point read, `query(...).first()` (#147) | `src/arcadedb/_native/{codec,database,lib,records}.py` |
| f9804d8 | native: skip the decode hook when a reply holds no tagged value (#151) (#152) | `src/arcadedb/_native/codec.py` |
| 2d302e8 | vectors: `rerank_oversample` on BINARY, `queryNodes` where, indexed pre-filter, ArcadeDB 26.11.1 (#148) | `src/arcadedb/{core,vector}.py`, `_native/schema_objects.py` |
| 6a390f2 | native: ship `libjvector-aarch64.so` in the Linux aarch64 wheel; state the real provider default (#145) | `native/scripts/build-image.sh`, `native/wheel/{NOTICE,THIRD_PARTY_NOTICES.md,build_wheel.py,gen_notices.py}`, `ArcadeNative.java`, `scripts/select_matrix.py` |
| a7082f6 | bind positional integer and bool ndarrays as lists, not `float[]` (#142) (#143) | `src/arcadedb/core.py` |

Docs, tests and examples only (no wheel content): f53c0a1 (#146 durability docs), b2d9f2d (#141 tests under `tmp_path`), cda51dc (#137/#139 examples uv bootstrap), 4e9e9b3 (#149/#150 PQ test fix).

## Scripts

Common variables and helpers: `common.sh`. Every script refuses to start when its own marker exists, and writes its marker only after its checks hold.

| script | what | queue line |
|---|---|---|
| `01-prepare.sh` | `git archive` of dd45b53947 into `$N/src`, bare `$N/commit.git` with `HEAD` = the commit (`build_wheel.py` reads it for `SOURCE_COMMIT`), archive checked equal to the commit; engine Maven repo copied from `native-e353330c5c/m2` after checking the engine jar's `buildNumber` and its sha256 against the one the old `01-engine-install.sh` recorded (no second engine compile) | `pair-dd45b53947-prepare` |
| `02-native-image.sh` | the container image build (same flags as the old `02-native-image.sh`); also requires the `Executing: ...native-image` line of `build.log` to carry exactly `-O3`, the glibc 2.28 floor, and `buildNumber = e353330c5c...` in `libarcadedb.so` | `pair-dd45b53947-native-image` |
| `03-wheel.sh` | `native/wheel/build_wheel.py` with `GIT_DIR` set, auditwheel, twine, name check | `pair-dd45b53947-native-wheel` |
| `04-verify.sh` | wheel library = step 2 library, engine `buildNumber`, then in a throwaway `uv run --no-project --with <wheel>` env: `SOURCE_COMMIT` = the 40-character commit, `ENGINE_VERSION`, `NATIVE_IMAGE` names `-O3`; `smoke_wheel.py` on the host and in the glibc 2.28 container; `04.done` | `pair-dd45b53947-native-verify` |
| `05-jvm-build.sh` | `scripts/build.sh linux/amd64 3.12 $JARS` from a second `git archive` in `$P/jvm-src` | `pair-dd45b53947-jvm-build` |
| `06-jvm-verify.sh` | engine jar inside the wheel has `buildNumber e353330c5c...` and every wheel jar also present in `$JARS` is byte-identical; `wheel_vs_src.py` (every `arcadedb/**/*.py` byte-identical to the archive; the JVM wheel has no `_build_info`, so the bindings commit is proved by content); throwaway env starts the JVM, reports the engine build via `Constants.getBuildNumber()`, runs one SQL and one openCypher query; `06.done` | `pair-dd45b53947-jvm-verify` |
| `07-pair.sh` | assembles the pair directory, `SHA256SUMS`, `SOURCE.txt` with tree hashes (same `th()` as `tools/repin_native_pair.sh`); needs `04.done` and `06.done` for these exact files; `07.done` | `pair-dd45b53947-pair` |

Helpers (compiled and pyflakes-checked): `check_wheel_name.py`, `native_info.py`, `jvm_smoke.py`, `wheel_vs_src.py`.

## How a study re-pins to it

Point the study's `env.sh` (and `SHA256SUMS`/`PINS`) at the wheels in the pair directory and replace the sha256 and tree hash values with those in `merged-wheels-pair-dd45b53947-e353330c5c/SOURCE.txt` and `SHA256SUMS`; `prep.sh` scripts copy from that directory (`SRC=merged-wheels-pair-dd45b53947-e353330c5c`). Native-only studies read `native/`, JVM studies `jvm/` (or `jvm-e353330c5c/`). A study that already has a timed result directory (`ab/`) is not re-pinned: it is a new study or a new row set at the new pin ("extend, never re-measure"). `tools/repin_native_pair.sh` is hard-coded to the old pair (JVM wheel path and sha256, `bindings 4d012f3114` in the `04.done` check, pair directory name); it needs a parameterised copy before it can do this one. That is not done here.
