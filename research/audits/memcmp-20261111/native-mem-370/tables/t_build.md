| option | set today to | where |
|---|---|---|
| optimization level | `-O3` | `build-image.sh` passes it; the `pom.xml` default is `-Os` |
| target CPU | `-march=compatibility` | `build-image.sh` (baseline x86-64); the wheel records `GraalVM CE 25.4.4.1.1, -O3, -march=compatibility` |
| garbage collector | no `--gc=` option anywhere | GraalVM CE then uses its default collector, the generational one (`GC(0) Pause Incremental GC` appears in the PrintGC log of the `-Xmx64m` run in section 1) |
| heap limits at build time | no `-R:` option, no `MaxHeapSize` or `MinHeapSize` | searched `pom.xml`, `build-image.sh`, `native-image.properties`, the wheel loader |
| maximum heap at run time | `-XX:MaximumHeapSizePercent=50` | added by the wheel loader unless the user gives `-Xmx`, `-XX:MaximumHeapSizePercent=` or `-XX:MaxRAM=` |
| other isolate arguments | log directory and logging config only | `ARCADEDB_NATIVE_ISOLATE_ARGS` is appended in front (`-Xmx64m` of the issue's last row came this way) |
| image kind | shared library (`<sharedLibrary>true</sharedLibrary>`) | `native-maven-plugin` 1.1.14, `--no-fallback` |
| builder options (Linux x86-64 release build) | `-J-Dfastops.mode=1 -J-Xmx12g -H:-VectorAPISupport -H:+PrintAnalysisCallTree -march=compatibility` | `NATIVE_IMAGE_OPTIONS` in `build-image.sh` with the values of the Linux x86-64 entry of `select_native_matrix.py` (`NI_EXTRA` is empty there); `-J-Xmx` is the builder's heap, not the library's |
| vector API | `--add-modules=jdk.incubator.vector`, `-H:-VectorAPISupport` | jvector scalar provider; Highway library shipped beside the image |
| initialized at build time | `io.github.jbellis.jvector.vector.cnative.FastMode, io.github.jbellis.jvector.vector.cnative.FfmKernels`, `org.slf4j, org.slf4j.helpers, org.slf4j.spi, org.slf4j.event, org.slf4j.jul` | `pom.xml`; everything else follows the GraalVM default |
| initialized at run time | `org.wildfly.common.net.HostName` | `pom.xml` |
| force-inlined methods | 9 jvector methods (`-H:PriorityForceInline`) | `native-image.properties`; resource bundle `XMLMessages` included |
| reachability metadata | 819 reflection entries, 58 resource entries, 0 bundles | `reachability-metadata.json` (120791 bytes); `-H:IncludeResources=.*` is not used |
| URL protocols | `http,https` | `pom.xml` |
| engine modules in the image | 10: `arcadedb-bolt`, `arcadedb-console`, `arcadedb-engine`, `arcadedb-graphql`, `arcadedb-integration`, `arcadedb-mcp`, `arcadedb-network`, `arcadedb-postgresw`, `arcadedb-redisw`, `arcadedb-server` | `pom.xml` dependencies (plus jvector 4.0.2, jboss-threads, smallrye-common, slf4j-jdk14) |
| engine modules left out | `com.arcadedb:arcadedb-gremlin`, `com.arcadedb:arcadedb-grpcw`, `com.arcadedb:arcadedb-ha-raft`, `com.arcadedb:arcadedb-metrics`, `com.arcadedb:arcadedb-mongodbw`, `com.arcadedb:arcadedb-tracing`, `com.fasterxml.jackson.core:*`, `com.fasterxml.jackson.dataformat:*`, `com.fasterxml.jackson.datatype:*`, `org.apache.commons:commons-math3`, `org.graalvm.js:*`, `org.graalvm.polyglot:js`, `org.graalvm.regex:*`, `org.graalvm.shadowed:icu4j`, `org.graalvm.truffle:*`, `org.jline:*`, `org.xerial.snappy:*` | `pom.xml` exclusions on every engine module (artifact ids; `*` = whole group) |
| symbols | no `.symtab` section in the shipped library | section headers of the shipped `libarcadedb.so` |
