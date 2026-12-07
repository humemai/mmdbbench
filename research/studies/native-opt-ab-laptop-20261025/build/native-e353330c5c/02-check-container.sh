#!/usr/bin/env bash
# Cheap plumbing check for step 2: the manylinux_2_28 container starts, sees GraalVM and the installed engine, and Maven (the glue's pom,
# arcadedb.version=26.11.1-SNAPSHOT) resolves the engine jar from the private m2. Compiles nothing. Through quiet_build, MEASURE=0 NEED_GB=4 JOB_MEM_GB=6.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/common.sh
check_trees
docker image inspect "$IMAGE" > /dev/null
trap give_back EXIT
mkdir -p "$B/lib" "$B/logs"
docker run --rm --cpuset-cpus "${HEAVY_CPUS:-8-15}" -m 6g --memory-swap 6g \
  -v "$NWT:/work" -v "$G:/graalvm:ro" -v "$B/lib:/out" -v "$B/m2:/root/.m2" \
  -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" "$IMAGE" bash -euo pipefail -c '
    ldd --version | sed -n 1p; uname -m
    rpm -q zlib-devel unzip which
    /graalvm/bin/java -version 2>&1 | sed -n 1p
    /graalvm/bin/native-image --version | sed -n 1p
    export JAVA_HOME=/graalvm PATH=/graalvm/bin:$PATH
    cd /work/native
    ./mvnw -B -q --no-transfer-progress -f pom.xml -Darcadedb.version="$ARCADEDB_ENGINE_VERSION" -Dgraalvm.version=25.4.4.1.1 -DincludeScope=runtime \
      dependency:build-classpath -Dmdep.outputFile=/out/check-runtime.cp
    tr ":" "\n" < /out/check-runtime.cp | grep -E "arcadedb-(engine|server|network|integration|console|postgresw|redisw|bolt|graphql|mcp)-"
  ' 2>&1 | tee "$B/logs/02-check.log"
grep -q "/root/.m2/repository/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar" "$B/logs/02-check.log"
echo "container check ok"
