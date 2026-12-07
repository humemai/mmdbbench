| JVM setting in effect | value |
|---|---|
| JVM | OpenJDK 64-Bit Server VM, 25.0.5 (the JRE bundled in the wheel) |
| collector | G1 (`UseG1GC=true`, `UseSerialGC=false`; MXBeans: G1 Young Generation, G1 Concurrent GC, G1 Old Generation) |
| maximum heap | `-XX:MaxRAMPercentage=50` added by the wheel; `MaxHeapSize` = 15544 MiB on this host (half of its 30 GiB of RAM) |
| initial heap | no `-Xms`; `InitialHeapSize` = 488 MiB (JVM default, 1/64 of RAM); `Runtime.totalMemory()` = 32 MiB when probed |
| object headers | `-XX:+UseCompactObjectHeaders` added by the wheel (`UseCompactObjectHeaders=true`) |
| compressed oops / class pointers | true / true |
| G1 region size | 8 MiB |
| code cache, compiler threads | `ReservedCodeCacheSize` = 240 MiB, `CICompilerCount` = 12, tiered up to level 4 |
| AOT cache | off: `AOTCache` is empty in the running JVM (the wheel enables it only with `ARCADEDB_AOT` or `aot=True`, default off) |
| class-data sharing | the bundled JRE ships `classes_coh.jsa` (14.4 MiB) in `lib/server`; the JVM uses its default archive unless `-Xshare:off` (not verified in this run) |
| JVM threads when probed | 10 |
| cores seen | 16 |
