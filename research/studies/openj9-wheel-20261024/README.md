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

## Results (generated by make_table.py from results.tsv; median [min-max] over reps, indicative only)

| metric | unit | Temurin 25 (JVM wheel) | Semeru 25 / OpenJ9 | Semeru + shared class cache | native wheel dev1 |
|---|---|---|---|---|---|
| cold_first_query_ms | ms | 741.4 [734.6-763.2] (n=3) | 859.9 [827.3-938] (n=3) | 749.4 [748.4-757.3] (n=3) | 95.04 [90.34-95.48] (n=3) |
| cold_import_ms | ms | 68.86 [66.03-71.14] (n=3) | 101.7 [66.17-108.7] (n=3) | 86.4 [77.38-98.99] (n=3) | 51.13 [50.58-58.27] (n=3) |
| cold_create_ms | ms | 475.4 [470.4-499.3] (n=3) | 498 [472.3-546.3] (n=3) | 447.6 [419.8-459.7] (n=3) | 29.91 [29.08-36.92] (n=3) |
| cold_query_ms | ms | 195 [188.1-204.9] (n=3) | 278.9 [263.1-290] (n=3) | 215.4 [211.3-238.5] (n=3) | 7.43 [6.859-10.68] (n=3) |
| cold_rss_mib | MiB | 147.4 [146.4-148.7] (n=3) | 191.6 [191.4-192.2] (n=3) | 170.4 [151.2-182.7] (n=3) | 96.7 [96.68-98.43] (n=3) |
| peak_rss_cold_mib | MiB | 147.4 [146.4-148.7] (n=3) | 191.6 [191.4-192.2] (n=3) | 171.1 [151.2-183.9] (n=3) | 96.7 [96.68-98.43] (n=3) |
| insert_100k_ms | ms | 1787 [1762-1853] (n=3) | 3075 [3071-3124] (n=3) | 3669 [3582-4372] (n=3) | 1934 [1933-1939] (n=3) |
| lookup_10k_1st_ms | ms | 414.5 [408.4-430.5] (n=3) | 508.2 [504.4-584.2] (n=3) | 541.5 [529.9-600.2] (n=3) | 217.8 [217.4-218.2] (n=3) |
| lookup_10k_warm_ms | ms | 183.8 [182.9-202.9] (n=3) | 368.3 [357.1-370.2] (n=3) | 416.6 [403.4-448.6] (n=3) | 210.4 [209.6-211] (n=3) |
| update_10k_ms | ms | 551.8 [496-604] (n=3) | 703.6 [689.4-763.9] (n=3) | 874.2 [770-1054] (n=3) | 384.3 [384.3-389.6] (n=3) |
| peak_rss_oltp_mib | MiB | 348.3 [343.3-377.3] (n=3) | 340.7 [300.4-435.3] (n=3) | 210.4 [205-213.6] (n=3) | 169.6 [169.2-172.2] (n=3) |
| load_1M_ms | ms | 9978 [9833-10233] (n=3) | 20036 [19899-20148] (n=3) | 26105 [24227-26916] (n=3) | 17071 [16857-17148] (n=3) |
| sql_read_set_1st_ms | ms | 1327 [1214-1386] (n=3) | 984.2 [883.1-1308] (n=3) | 1224 [1092-1447] (n=3) | 475.2 [463.6-475.4] (n=3) |
| sql_read_set_warm_ms | ms | 165.3 [155.7-198.4] (n=3) | 311.1 [310.3-359] (n=3) | 525.4 [362.9-676.4] (n=3) | 384.8 [383.5-397.7] (n=3) |
| q_groupby_grp_1st_ms | ms | 502.8 [501.4-508] (n=3) | 558.6 [497.4-625.8] (n=3) | 545 [520.4-610] (n=3) | 163.8 [156.7-169.2] (n=3) |
| q_groupby_grp_warm_ms | ms | 46.19 [40.21-53.12] (n=3) | 88.7 [80.53-98.85] (n=3) | 108.8 [91.87-213.1] (n=3) | 111.5 [108.8-112.8] (n=3) |
| q_groupby_two_orderby_sum_1st_ms | ms | 325.2 [304.7-360.7] (n=3) | 138.6 [136-196.3] (n=3) | 182.7 [155.1-237.2] (n=3) | 121.1 [119.5-127.5] (n=3) |
| q_groupby_two_orderby_sum_warm_ms | ms | 55.18 [49.29-74.64] (n=3) | 95.71 [92.31-103.9] (n=3) | 106 [99.98-205] (n=3) | 103.5 [101.8-106.6] (n=3) |
| q_orderby_val_limit_1st_ms | ms | 332.5 [262.2-369.4] (n=3) | 142 [122.2-281.7] (n=3) | 335 [144.2-348.3] (n=3) | 101.7 [99.87-106.5] (n=3) |
| q_orderby_val_limit_warm_ms | ms | 38.33 [34.2-44.08] (n=3) | 77.82 [74.85-79.91] (n=3) | 135.3 [88.71-191.7] (n=3) | 87.99 [87.93-96.44] (n=3) |
| q_filter_count_1st_ms | ms | 148.3 [125.4-187.2] (n=3) | 167.4 [105.1-204.1] (n=3) | 248.2 [185.4-251.8] (n=3) | 82.26 [80.97-85.32] (n=3) |
| q_filter_count_warm_ms | ms | 26.56 [25.6-32.04] (n=3) | 56.22 [55.28-76.41] (n=3) | 118.8 [82.38-123] (n=3) | 83.25 [81.8-83.67] (n=3) |
| peak_rss_sql_mib | MiB | 982.6 [876.7-1032] (n=3) | 574.2 [525.4-592.6] (n=3) | 539.7 [450.1-546.3] (n=3) | 343.6 [336.5-345.4] (n=3) |
| vertices_100k_ms | ms | 1656 [1605-1736] (n=3) | 3071 [2967-3129] (n=3) | 3656 [3582-4065] (n=3) | 2009 [2001-2009] (n=3) |
| edges_500k_ms | ms | 19851 [19080-19948] (n=3) | 37471 [36788-38722] (n=3) | 42081 [41711-44135] (n=3) | 39387 [39182-39700] (n=3) |
| two_hop_sql_match_1000_1st_ms | ms | 401.6 [381.4-416.2] (n=3) | 754.4 [643.5-794.3] (n=3) | 655.2 [643.5-891.4] (n=3) | 193.1 [177.3-194.7] (n=3) |
| two_hop_sql_match_1000_warm_ms | ms | 159.8 [147.2-162.6] (n=3) | 159.4 [158.2-160] (n=3) | 168.2 [158.9-174.6] (n=3) | 162.2 [147.2-165.5] (n=3) |
| two_hop_cypher_1000_1st_ms | ms | 311.1 [295.8-312.1] (n=3) | 615 [583.1-634.8] (n=3) | 637.4 [521-703] (n=3) | 111.2 [106.6-116.1] (n=3) |
| two_hop_cypher_1000_warm_ms | ms | 94.6 [82.3-94.66] (n=3) | 117.6 [114.1-117.9] (n=3) | 121.6 [120.4-124.7] (n=3) | 98.93 [98.04-100.1] (n=3) |
| peak_rss_graph_mib | MiB | 1097 [988.3-1125] (n=3) | 573.4 [553.9-667.9] (n=3) | 569.3 [553.4-571.9] (n=3) | 515.4 [494.1-540] (n=3) |

VM string read inside each process (java.vm.name + version, or the native isolate diag):

- T Temurin 25 (JVM wheel): OpenJDK_64-Bit_Server_VM_25.0.4.1+11-LTS
- S Semeru 25 / OpenJ9: Eclipse_OpenJ9_VM_25.0.4.1+1-openj9-0.61.0
- C Semeru + shared class cache: Eclipse_OpenJ9_VM_25.0.4.1+1-openj9-0.61.0
- N native wheel dev1: native-isolate:java=25.0.4.1.1+1-jvmci-25.4-b23,vector_module=True,max_heap=4294967296

Bindings tests subset (tests_subset.sh), last line of pytest per arm:

- temurin: 21 failed, 195 passed, 1 skipped in 10.98s
- semeru: 21 failed, 195 passed, 1 skipped in 20.63s

## Tests (2026-10-24)

The bindings test subset (core, cypher, graph, vector x4, jvm, concurrency) from the current tree against the published 26.10.2 wheel: 195 passed, 21 failed, 1 skipped on BOTH Temurin and Semeru, the same 21 tests on both (tests newer than the wheel, e.g. `IndexType.LSM_SPARSE_VECTOR`, new jvm.py heap helpers). No OpenJ9-specific failure.
