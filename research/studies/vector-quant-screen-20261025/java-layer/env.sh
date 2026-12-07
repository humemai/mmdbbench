# env.sh: sourced by the scripts of java-layer (bash). Laptop only; nothing here touches mini.
JL=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SCR=${SC:-$HOME/build-scratch/vector-quant-screen}                  # big files: disk, not /tmp (RAM)
# L1JVECTOR=int8 (2026-10-26): the INT8 variant. Same layer, but jvector PR #709 head 575dcee1b (build-jvector-int8.sh) replaces the wheel's jvector-4.0.1.jar, the classes are the int8 Maven profile's (target-int8/), and
# outputs go to layer1-out-int8 / layer1-work-int8, so no result of the 4.0.1 runs is touched. Only jv-FP32 and jv-INT8 run in it (README "jvector INT8 arm").
L1JVECTOR=${L1JVECTOR:-}
if [ "$L1JVECTOR" = int8 ]; then SUF=-int8; CLS=$JL/target-int8/classes; MANIFEST=MANIFEST-int8.txt
  INT8_JAR=${INT8_JAR:-$(ls "$HOME"/build-scratch/jvector-int8-575dcee/mrjar/jvector-[0-9]*.jar 2> /dev/null | grep -v -e sources -e javadoc | head -1 || true)}
elif [ -n "${L1MAIN:-}" ]; then
  # L1MAIN=<sha10> (2026-10-28): the MAIN variant (README "Main variant"): the ArcadeDB arms AND the jvector arms run on the jars of upstream main commit <sha10> (engine 26.11.1-SNAPSHOT + jvector 4.0.2, ~/build-scratch/jars-<sha10>/arcadedb-lib, BUILD-INFO.txt),
  # not on the pinned wheel (26.10.2 + jvector 4.0.1). A separate tree like the INT8 and Lucene variants: classes target-main-<sha10>/ (build-main-layer.sh), outputs layer1-out-main-<sha10>, work layer1-work-main-<sha10>; nothing is linked in from the
  # default tree (databases and graph files are built fresh by the main engine; only the prepared data arrays are shared). Used by q_time_main.sh, prep_main_cell.sh, dry_main.sh, build-main-layer.sh.
  SUF=-main-$L1MAIN; CLS=$JL/target-main-$L1MAIN/classes; MANIFEST=MANIFEST-main-$L1MAIN.txt; INT8_JAR=
  MJARS=${MJARS:-$HOME/build-scratch/jars-$L1MAIN/arcadedb-lib}
  # L1SVG=1 (2026-10-30, README "storeVectorsInGraph arm"): only the CLASSES and the MANIFEST move (target-main-<sha10>-svg/, MANIFEST-main-<sha10>-svg.txt: the sources now have the ad-NONE-SVG arm); out and work dirs stay the main variant's,
  # so jv-FP32 and ad-NONE are not re-prepared and the finished main tree (classes, MANIFEST, ab/) is never rewritten. Used by build-main-svg-layer.sh, prep_main_svg_cell.sh, dry_main_svg.sh, q_time_main_svg.sh.
  [ -z "${L1SVG:-}" ] || { CLS=$JL/target-main-$L1MAIN-svg/classes; MANIFEST=MANIFEST-main-$L1MAIN-svg.txt; }
elif [ -n "${L1LUCENE:-}" ]; then
  # L1LUCENE=1 (2026-10-27): the Lucene variant, like the INT8 one a separate tree: the default 4.0.1 jars plus lucene-core 10.5.2, the classes of the Maven profile lucene (target-lucene/), outputs and work in
  # layer1-out-lucene / layer1-work-lucene. The prepared jvector / ArcadeDB files of a cell (done markers, logs, graph files, databases) are SYMLINKED in read-only by run_ab_java.sh (link step), so nothing of
  # the default tree is written. Used by q_time_lucene.sh, q_time_build.sh, prep_lucene_cell.sh, dry_lucene.sh.
  SUF=-lucene; CLS=$JL/target-lucene/classes; MANIFEST=MANIFEST-lucene.txt; INT8_JAR=
else SUF=; CLS=$JL/target/classes; MANIFEST=MANIFEST.txt; INT8_JAR=; fi
# L1AD=<sha10> (2026-10-29, README "Re-pin 2026-10-29"): the AD variant. Combines with L1LUCENE=1 (build study, env-ext.sh for the reopen study) and swaps ONLY the ArcadeDB jars: arcadedb-engine and arcadedb-network (plus the third-party jars they need)
# come from ADJARS (~/build-scratch/jars-<sha10>/arcadedb-lib, upstream main), the jvector jar is main's 4.0.2 for the ad-* AND the jv-* arms (L1ADJVECTOR=keep would keep the wheel's 4.0.1), lucene-core is the study's. Own out/work trees (suffix -ad<sha10>); the ad-* and jv-* prep of the
# default tree is NOT linked in (run_ab_java.sh / run_ab_ext.sh link step), except as a done marker for the build study, which builds its own database. Not combinable with L1MAIN or L1JVECTOR=int8.
if [ -n "${L1AD:-}" ]; then
  [ -z "${L1MAIN:-}" ] && [ "$L1JVECTOR" != int8 ] || { echo "env.sh: L1AD does not combine with L1MAIN or L1JVECTOR=int8" >&2; return 4 2> /dev/null || exit 4; }
  ADJARS=${ADJARS:-$HOME/build-scratch/jars-$L1AD/arcadedb-lib}; SUF=$SUF-ad$L1AD
  [ -d "$ADJARS" ] || { echo "env.sh: no jars dir for L1AD=$L1AD: $ADJARS" >&2; return 4 2> /dev/null || exit 4; }
fi
LUCENE_JAR=${LUCENE_JAR:-$(readlink -f "$SCR")/lucene-ref/jars/lucene-core-10.5.2.jar}
DATA=${DATA:-$SCR/data}; WORK=${L1WORK:-$SCR/layer1-work$SUF}; OUT=${L1OUT:-$SCR/layer1-out$SUF}
# The engine layer runs against the jars of the pinned wheel (arcadedb-embedded 26.10.2.post1, ../uv.lock), the SAME jars the Python layer runs: jvector-4.0.1 + arcadedb-engine-26.10.2.
# To measure another engine build (the synced 26.11.1 line, which has findNeighbors with a rerank option) point WHEEL_JARS at its jars dir and rebuild (build.sh); MANIFEST.txt records which.
WHEEL_JARS=${WHEEL_JARS:-$(ls -d "$SCR"/venv/lib/python3*/site-packages/arcadedb_embedded/jars 2> /dev/null | head -1)}
# javac + Maven: not on PATH. GraalVM CE 25 (Apache-2.0-compatible; compile only) and the Maven of the maven wrapper cache. The benchmarks RUN on the host `java` (OpenJDK 25), like JvScreen.
BUILD_JDK=${BUILD_JDK:-$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1}
MVN=${MVN:-$(ls -d "$HOME"/.m2/wrapper/dists/apache-maven-*/*/bin/mvn 2> /dev/null | tail -1)}
# the engine's JVM flags that matter for jvector (Panama vector provider, as inside the wheel)
JFLAGS=(--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED)
# L1CLASSLOG=<path prefix>: every java process of the layer also writes its class-load log to <prefix>.<pid>.log (proof of which jar a class came from: grep 'LSMVectorIndex source:'). Off by default; never in a timed run.
[ -z "${L1CLASSLOG:-}" ] || JFLAGS+=("-Xlog:class+load:file=${L1CLASSLOG}.%p.log:none")
# runtime classpath: our classes + JMH libs + every jar of the wheel's jars dir except the Python bridge
l1_cp() { local c="$CLS" j b; if [ -n "${L1AD:-}" ]; then   # AD variant: our classes + JMH libs + main's engine/network and third-party jars (server-side arcadedb-* modules out) + the wheel's jvector 4.0.1 (L1ADJVECTOR=main: main's 4.0.2) + the lucene jar
    for j in "$JL"/target/lib/*.jar; do c="$c:$j"; done
    for j in "$ADJARS"/*.jar; do b=${j##*/}; case $b in arcadedb-engine-*|arcadedb-network-*) c="$c:$j";; arcadedb-*) ;; jvector-*) [ "${L1ADJVECTOR:-main}" = main ] && c="$c:$j";; *) c="$c:$j";; esac; done
    [ "${L1ADJVECTOR:-main}" = main ] || c="$c:$WHEEL_JARS/jvector-4.0.1.jar"
    [ -n "${L1LUCENE:-}" ] && c="$c:$LUCENE_JAR"; echo "$c"; return; fi
  if [ -n "${L1MAIN:-}" ]; then   # main variant: our classes + JMH libs + the engine/network/third-party jars of the main lib dir (the server-side arcadedb-* modules stay out, as in main-recheck/env.sh)
    for j in "$JL"/target/lib/*.jar; do c="$c:$j"; done; for j in "$MJARS"/*.jar; do b=${j##*/}; case $b in arcadedb-engine-*|arcadedb-network-*) c="$c:$j";; arcadedb-*) ;; *) c="$c:$j";; esac; done; echo "$c"; return; fi
  for j in "$JL"/target/lib/*.jar; do c="$c:$j"; done; for j in "$WHEEL_JARS"/*.jar; do case $j in *arcadedb-python-bridge*) ;; */jvector-4.0.1.jar) [ -z "$INT8_JAR" ] && c="$c:$j";; *) c="$c:$j";; esac; done; [ -n "$INT8_JAR" ] && c="$c:$INT8_JAR"; [ -n "${L1LUCENE:-}" ] && c="$c:$LUCENE_JAR"; echo "$c"; }
# l1_adskip FILE: 0 when this AD-variant tree must not link the 26.10.2-prep file FILE (ad-* always; jv-* too while the jvector jar is main's 4.0.2: their graph files and calibrations are 4.0.1's)
l1_adskip() { [ -n "${L1AD:-}" ] || return 1; case $1 in ad-*) return 0;; jv-*) [ "${L1ADJVECTOR:-main}" = main ];; *) return 1;; esac; }
# l1_adinfo: lines for arms.txt of an AD-variant study (empty otherwise): which jars the ArcadeDB arms ran on
l1_adinfo() { [ -n "${L1AD:-}" ] || return 0
  echo "AD VARIANT (README 'Re-pin 2026-10-29'): the ArcadeDB arms run on the engine of upstream main $L1AD; the MANIFEST lines above describe the default build, the jars below are what this study's classpath uses instead"
  echo "adjars: $ADJARS; engine commit (BUILD-INFO.txt): $(sed -n 's/^commit: //p' "$ADJARS/../BUILD-INFO.txt" 2> /dev/null || echo unknown); jvector (ad AND jv arms): ${L1ADJVECTOR:-main} ($([ "${L1ADJVECTOR:-main}" = main ] && echo "main's jvector-4.0.2" || echo "the wheel's jvector-4.0.1"))"
  ( cd "$ADJARS" && sha256sum arcadedb-engine-*.jar arcadedb-network-*.jar jvector-*.jar ); [ "${L1ADJVECTOR:-main}" = main ] || sha256sum "$WHEEL_JARS/jvector-4.0.1.jar"
  [ "${STUDY:-}" != build ] || echo "build study: the ad-* and jv-* done markers and query logs of this tree are the 26.10.2 prep's, linked as a gate only; the study times no query, and every ArcadeDB database is built fresh by BuildBench on the jars above"; }
# l1_calib LOGFILE: "EF RERANK" of the matched-recall setting that Layer1Main query wrote (RESULT phase=calib); empty when the arm skipped or the log has none
l1_calib() { grep -h '"phase":"calib"' "$1" 2> /dev/null | tail -1 | sed -E 's/.*"ef":([0-9-]+),"rerank":([0-9-]+).*/\1 \2/'; }
l1_reached() { grep -h '"phase":"calib"' "$1" 2> /dev/null | tail -1 | sed -E 's/.*"reached":(true|false).*/\1/'; }
l1_java() { java "${JFLAGS[@]}" -cp "$(l1_cp)" "$@"; }
