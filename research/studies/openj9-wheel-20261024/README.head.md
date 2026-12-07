# openj9-wheel-20261024: can Eclipse OpenJ9 (IBM Semeru open) replace the bundled Temurin JRE in the JVM wheel?

Question: swap the jlink-trimmed Temurin JRE of the published `arcadedb-embedded` 26.10.2 JVM wheel for one jlinked from IBM Semeru Runtime Open Edition 25 (OpenJ9), and compare it with Temurin and with the native wheel. **Untimed and indicative only: no speed claim is made from this folder.** Laptop, cores 4,5,8-15 (never 6,7), through `quiet_build.sh`.

## Verdict (feasibility, 2026-10-24)

**It runs, but it is a worse fit for this engine today.** JPype 1.7.1 starts OpenJ9, `import arcadedb_embedded`, create database, SQL, Cypher, and a vector index build and search all work (`feas-semeru.out`, 50/50 top-1 against numpy). The Vector API loads (`jdk.incubator.vector` is in the boot layer, jvector picks `PanamaVectorizationProvider`), but the provider class name is the same on both JVMs and says nothing about SIMD: timing shows OpenJ9 runs the vector code roughly 4x slower on a jvector dot product loop and about 7x slower on a 5000x64 index build (`feas-*.out`, one run each, indicative). The reading that fits is that OpenJ9 on x86_64 does not intrinsify the incubating Vector API and executes the Java fallback (scalar); this was inferred from timing, not from a JIT log (OpenJ9 has no HotSpot-style intrinsics print).

## What was set up

- Semeru open JDK 25.0.4.15 (`OpenJ9 0.61.0`, JDK 25.0.4.1), `ibm-semeru-open-jdk_x64_linux_25.0.4.15.tar.gz` from github.com/ibmruntimes/semeru25-binaries release `jdk-25.0.4.15`, SHA-256 `56c26f137607ce5b4301a9958e4a43fa32a04c2e66bb75282ca19b4c12be8433` equal to the release's `.sha256.txt`. Kept under `~/build-scratch/openj9/`. The engine requires Java 21 (pom `release` 21); the wheel runs 25.
- `make_semeru_wheel.sh`: jlink with the module list read from the wheel's own `jre/release`, `--strip-debug --compress=zip-6` (82 MB vs the 64 MB Temurin JRE; 128 MB without compression), `jre/` replaced in a copy of the published wheel. No source change to the bindings: `jvm.py` finds `jre/lib/server/libjvm.so`, which OpenJ9 also ships there.
- **jlink gotcha**: the jlinked Semeru image lacks `lib/default/libj9shr29.so` (shared class cache library), so `-Xshareclasses` fails with `JVMJ9VM011W Unable to load j9shr29` / `JVMJ9VM004E`. The script copies it (and the two trace-format `.dat` files) from the JDK. Anyone shipping an OpenJ9 jlink image has to do the same.
- Arms in `run_all.sh`: **T** Temurin wheel, **S** Semeru wheel, **C** Semeru + `-Xshareclasses:cacheDir=...,name=arcadedb -Xscmx200m` (cache warmed by a cold and an oltp run first, then cold processes), **N** published `arcadedb-embedded-native` 26.10.2.dev1 (PyPI sha256 `b9a48695...`, `manylinux_2_34_x86_64`), run through the same `alias/` shim as `../native-ab-laptop-20261022`. 3 reps, arm order rotated per rep (TSCN, SCNT, CNTS), each workload (cold, oltp, sql, graph) in a fresh process.
- `probe.py` is the `../native-ab-laptop-20261022/probe.py` workloads unchanged, except that every RESULT row ends with `vm=<java.vm.name + version read in the process>` (native: the isolate diag). `run_all.sh` exits 4 if a process reports another VM than the arm intends, and exits 1 after 3 consecutive processes without a RESULT line; raw stdout+stderr of each process is kept unfiltered in `raw/`.
- Tests: `tests_subset.sh` runs core, cypher, graph, vector (4 files), jvm and concurrency tests of the bindings against the Temurin and the Semeru wheel (same file list, same cores).

## JVM flag mapping (HotSpot flags the wheel's `jvm.py` passes -> OpenJ9)

| flag from jvm.py / docs | OpenJ9 behaviour |
|---|---|
| `--add-modules=jdk.incubator.vector`, `--enable-native-access=ALL-UNNAMED`, `--add-opens=...`, `-Dfile.encoding`, `-Djava.awt.headless`, `-D...` | accepted as is |
| `-Xmx`, `-Xms` | accepted |
| `-XX:MaxRAMPercentage=50` (current `jvm.py` default; the 26.10.2 wheel passes `-Xmx4g`) | supported by OpenJ9 (also `-XX:InitialRAMPercentage`) |
| `-XX:+UseCompactObjectHeaders` | not an OpenJ9 option: **silently ignored** (OpenJ9 ignores unknown `-XX:` options), so no compact headers; the JVM starts normally |
| `-XX:ErrorFile=<log>/hs_err_pid%p.log` | ignored; OpenJ9 writes `javacore`/`Snap`/core files to its own paths (`-Xdump:java:file=...`, `-Xdump:directory=`) |
| `-XX:+UseG1GC` (not set by jvm.py, but common in user args) | would be ignored; OpenJ9 default GC is `gencon` (`-Xgcpolicy:gencon`; `balanced`, `optthruput`, `metronome` exist); MXBeans report `scavenge`/`global` |
| `-XX:MaxDirectMemorySize` | supported |
| `-Xshareclasses:cacheDir=DIR,name=N`, `-Xscmx` | OpenJ9 only; works once `libj9shr29.so` is in the image (see above); pass through `ARCADEDB_JVM_ARGS` |

## Licences (from the downloaded tarball)

`legal/java.base/LICENSE` is GPLv2 and `ADDITIONAL_LICENSE_INFO` / `ASSEMBLY_EXCEPTION` give the Classpath exception, i.e. the OpenJDK class libraries are GPLv2+CE exactly as for Temurin. `legal/java.base/openj9-licenses` (the OpenJ9 and OMR component licence text shipped in the tarball) says the OpenJ9 programs are available under the Eclipse Public License 2.0 **or** the Apache License 2.0, with SPDX line `EPL-2.0 OR Apache-2.0 OR GPL-2.0-only WITH Classpath-exception-2.0 OR GPL-2.0-only WITH OpenJDK-assembly-exception-1.0`; `epl-2.0.html` and `openj9-notices.md` are shipped too. The release page says "License: GPL v2 with Classpath exception" (the class-library part). Net: Apache-2.0 compatible on the same terms as Temurin (GPLv2+CE runtime, shipped as a separate JRE directory). Shipping needs the `legal/` tree kept in the wheel (jlink copies it into `jre/legal`).
