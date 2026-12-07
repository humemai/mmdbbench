#!/usr/bin/env bash
# Mini, detached. Builds, on cores 12-17 at nice 19, for JDK 25 and JDK 21 (Temurin images):
#   11298 before (parent of the #11319 merge) and 11298 merge: engine + network + third-party jars
#   11373 before (parent of the #11374 merge) and 11373 current build (7c6271896839): engine, network, server, mongodbw + third-party jars
# Sources are plain directories made with git archive (the images have no git), the build number is passed by hand.
set -uo pipefail
D="$HOME/build-scratch/arcadedb-13096"; V="$D/v3"
mkdir -p "$V/logs" "$V/jars" "$V/s"
rm -f "$V/logs/BUILD_DONE" "$V/logs/BUILD_FAILED"
SRC="$D/src"
arch() { # name sha
  [ -d "$V/s/$1" ] && return 0
  mkdir -p "$V/s/$1" && git -C "$SRC" archive "$2" | tar -x -C "$V/s/$1" || return 1
}
arch s-11298-before 992333cb6072b1531d41ddbd55c0aa303ba744b6 || { echo ARCHIVE-FAIL; exit 2; }
arch s-11298-merge efe93a598d007d9bb23225ba1dcd4998b088a2ea || { echo ARCHIVE-FAIL; exit 2; }
arch s-11373-before 652a89f3e5e74b294760ed9e219a3ddca00203b8 || { echo ARCHIVE-FAIL; exit 2; }

build() { # label srcdir sha12 jdk image modules
  local label=$1 src=$2 sha=$3 jdk=$4 image=$5 mods=$6 out="$V/jars/$1-jdk$4"
  echo "######## $label jdk$jdk start $(date -u +%FT%TZ)"
  rm -rf "$src/deps" "$out"
  docker run --rm --name "v3-build-$label-jdk$jdk" --cpuset-cpus=12-17 --memory=16g \
    -u "$(id -u):$(id -g)" -e HOME=/work/home -e MAVEN_USER_HOME=/work/m2 \
    -v "$src:/src" -v "$D/m2:/work/m2" -v "$D/home:/work/home" -w /src \
    --entrypoint bash "$image" -c \
    "java -version 2>&1; nice -n 19 ./mvnw -B -ntp -T 4 -Dmaven.repo.local=/work/m2/repository -Dmaven.buildNumber.revisionOnScmFailure=$sha -pl $mods -am -DskipTests clean package dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=/src/deps" \
    > "$V/logs/build-$label-jdk$jdk.log" 2>&1
  local rc=$?
  echo "build $label jdk$jdk rc=$rc end $(date -u +%FT%TZ)"
  grep -E 'BUILD|Total time' "$V/logs/build-$label-jdk$jdk.log" | cut -c1-160
  [ "$rc" -eq 0 ] || { echo "BUILD-FAILED $label jdk$jdk"; tail -n 25 "$V/logs/build-$label-jdk$jdk.log" | cut -c1-250; touch "$V/logs/BUILD_FAILED"; return 1; }
  mkdir -p "$out" && cp "$src"/deps/*.jar "$out/" || return 1
  for m in engine network server mongodbw; do
    f="$src/$m/target/arcadedb-$m-26.12.1-SNAPSHOT.jar"
    [ -f "$f" ] && cp "$f" "$out/" && echo "jar $m: $(basename "$f")"
  done
  echo "jar count: $(ls "$out" | wc -l)"
  # duplicate artifacts under different versions on one classpath are a build defect
  ls "$out" | sed -E 's/-[0-9][0-9A-Za-z.+_-]*\.jar$//' | sort | uniq -d | sed 's/^/DUPLICATE ARTIFACT: /'
  (cd "$out" && sha256sum arcadedb-engine-*.jar)
}
J25=eclipse-temurin:25-jdk
J21=maven:3.9-eclipse-temurin-21
for spec in "25 $J25" "21 $J21"; do
  set -- $spec; jdk=$1; image=$2
  build 11298-before "$V/s/s-11298-before" 992333cb6072 "$jdk" "$image" engine || exit 1
  build 11298-merge "$V/s/s-11298-merge" efe93a598d00 "$jdk" "$image" engine || exit 1
  build 11373-before "$V/s/s-11373-before" 652a89f3e5e7 "$jdk" "$image" mongodbw || exit 1
  build 11373-cur "$SRC" 7c6271896839 "$jdk" "$image" mongodbw || exit 1
done
echo "BUILD ALL DONE $(date -u +%FT%TZ)"
touch "$V/logs/BUILD_DONE"
