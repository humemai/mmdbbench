# env.sh of jv-int8-r934c13/ (bash, sourced). Laptop only; nothing here touches mini or any file of java-layer/.
# The jvector INT8 re-run on datastax/jvector#709 head 934c13a1519e1a33dc4b513ef8793f1c83bded55 (README "jvector INT8 arm, re-run on the revised head", 2026-11-05).
# Derived from ../java-layer/env.sh (the L1JVECTOR=int8 branch only) so the finished 575dcee1b study (java-layer/, layer1-out-int8/, layer1-work-int8/, target-int8/) is never written:
# own classes (target/), own outputs (layer1-out-int8-r934c13), own work dir, own jar (jvector-int8-934c13a), own MANIFEST. Data arrays (DATA) are shared and read only.
# REMOVE WHEN: the re-run is decided in ../../../DECISIONS.md and posted on datastax/jvector#709.
JL=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SCR=${SC:-$HOME/build-scratch/vector-quant-screen}
export L1JVECTOR=int8
SUF=-int8-r934c13; CLS=$JL/target/classes; MANIFEST=MANIFEST-int8-r934c13.txt
INT8_JAR=${INT8_JAR:-$(ls "$HOME"/build-scratch/jvector-int8-934c13a/mrjar/jvector-[0-9]*.jar 2> /dev/null | grep -v -e sources -e javadoc | head -1 || true)}
DATA=${DATA:-$SCR/data}; WORK=${L1WORK:-$SCR/layer1-work$SUF}; OUT=${L1OUT:-$SCR/layer1-out$SUF}
# Same engine jars as the first INT8 run (arcadedb-embedded 26.10.2.post1 wheel: engine 26.10.2, agrona, slf4j; the wheel's jvector-4.0.1.jar is NOT on the classpath).
WHEEL_JARS=${WHEEL_JARS:-$(ls -d "$SCR"/venv/lib/python3*/site-packages/arcadedb_embedded/jars 2> /dev/null | head -1)}
BUILD_JDK=${BUILD_JDK:-$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1}
MVN=${MVN:-$(ls -d "$HOME"/.m2/wrapper/dists/apache-maven-*/*/bin/mvn 2> /dev/null | tail -1)}
JFLAGS=(--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED)
# L1CLASSLOG=<path prefix>: every java process also writes its class-load log to <prefix>.<pid>.log (proof of which jar a class came from). Off by default; never in a timed run.
[ -z "${L1CLASSLOG:-}" ] || JFLAGS+=("-Xlog:class+load:file=${L1CLASSLOG}.%p.log:none")
# runtime classpath: our classes + JMH libs (own target/lib) + every jar of the wheel's jars dir except the Python bridge and jvector-4.0.1.jar + the #709 re-pin jar
l1_cp() { local c="$CLS" j; for j in "$JL"/target/lib/*.jar; do c="$c:$j"; done
  for j in "$WHEEL_JARS"/*.jar; do case $j in *arcadedb-python-bridge*) ;; */jvector-4.0.1.jar) ;; *) c="$c:$j";; esac; done; echo "$c:$INT8_JAR"; }
# the AD / Lucene / main variants do not exist here; run_ab_java.sh still calls these two
l1_adskip() { return 1; }
l1_adinfo() { return 0; }
l1_calib() { grep -h '"phase":"calib"' "$1" 2> /dev/null | tail -1 | sed -E 's/.*"ef":([0-9-]+),"rerank":([0-9-]+).*/\1 \2/'; }
l1_reached() { grep -h '"phase":"calib"' "$1" 2> /dev/null | tail -1 | sed -E 's/.*"reached":(true|false).*/\1/'; }
l1_java() { java "${JFLAGS[@]}" -cp "$(l1_cp)" "$@"; }
