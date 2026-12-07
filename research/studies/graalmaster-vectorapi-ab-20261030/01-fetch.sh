#!/usr/bin/env bash
# Step 1 (host, network, light): fetch the pinned sources and the base JDK. Nothing is built.
#   oracle/graal at GRAAL_SHA (shallow, --depth 1), graalvm/mx at MX_TAG, labsjdk-ce (sha1 checked), the four jars of the #14751 reproducer (JvAll),
#   a new detached worktree of arcadedb-python at 4d012f3114 ($BWT), and com/arcadedb of the private m2 of native-e353330c5c (engine jars of e353330c5c).
# Queue: MEASURE 0, NEED_GB 2, JOB_MEM_GB 3. Disk: about 2.5 GB.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/graalmaster-vectorapi-ab-20261030/common.sh
LOG=$B/logs/01-fetch.log
exec > >(tee "$LOG") 2>&1
echo "01-fetch $(date -Is)"
docker image inspect "$IMAGE" > /dev/null
[ -f "$N/04.done" ] && [ -f "$N/lib/build.done" ] || { echo "the reference build $N is not finished (04.done)" >&2; exit 1; }
# 1. the pin is the merge of #14786 (read the PR, do not trust the constant)
m=$(gh api repos/oracle/graal/pulls/14786 --jq '.merge_commit_sha')
[ "$m" = "$GRAAL_SHA" ] || { echo "PR 14786 merge commit is $m, common.sh pins $GRAAL_SHA" >&2; exit 1; }
# 2. oracle/graal
mkdir -p "$B/src"
if [ ! -d "$B/src/graal/.git" ]; then git init -q "$B/src/graal"; fi
cd "$B/src/graal"
git fetch -q --depth 1 "$GRAAL_URL" "$GRAAL_SHA"
git checkout -q --detach FETCH_HEAD
[ "$(git rev-parse HEAD)" = "$GRAAL_SHA" ] || { echo "graal checkout is $(git rev-parse HEAD)" >&2; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "graal checkout is dirty" >&2; exit 1; }
# the toolchain versions must be the ones common.json of THIS commit asks for
want_mx=$(sed -n 's/.*"mx_version": *"\([^"]*\)".*/\1/p' common.json)
want_jdk=$(sed -n 's/.*"labsjdk-ce-latest": *{[^}]*"version": *"\([^"]*\)".*/\1/p' common.json)
echo "common.json: mx_version=$want_mx labsjdk-ce-latest=$want_jdk"
[ "$want_mx" = "$MX_TAG" ] || { echo "mx_version in common.json is $want_mx, not $MX_TAG" >&2; exit 1; }
[ "$JDK_FILE" = "labsjdk-$want_jdk-linux-amd64.tar.gz" ] || { echo "labsjdk-ce-latest is $want_jdk, JDK_FILE is $JDK_FILE" >&2; exit 1; }
# the fix is in the tree: the PR touched VectorAPIExpansionPhase
grep -q 'VectorAPIExpansionPhase' "$B/src/graal/compiler/src/jdk.graal.compiler/src/jdk/graal/compiler/vector/replacements/vectorapi/VectorAPIExpansionPhase.java"
git log -1 --format='graal %H %cI %s' | tee "$B/record/graal-commit.txt"
# 3. mx
if [ ! -x "$B/src/mx/mx" ]; then git clone -q --depth 1 --branch "$MX_TAG" https://github.com/graalvm/mx.git "$B/src/mx"; fi
"$B/src/mx/mx" version 2>&1 | tee "$B/record/mx-version.txt" | head -3 || true
git -C "$B/src/mx" describe --tags --exact-match | grep -qx "$MX_TAG"
# 4. labsjdk-ce, sha1 from the release
if [ ! -x "$B/jdk/home/bin/java" ]; then
  rm -rf "$B/jdk"; mkdir -p "$B/jdk/home"
  U=https://github.com/graalvm/labs-openjdk/releases/download/$JDK_TAG/${JDK_FILE//+/%2B}
  curl -fL --retry 3 -o "$B/jdk/jdk.tgz" "$U"
  curl -fL --retry 3 -o "$B/jdk/jdk.sha1" "$U.sha1"
  echo "$(cut -d' ' -f1 "$B/jdk/jdk.sha1")  $B/jdk/jdk.tgz" | sha1sum -c -
  sha256sum "$B/jdk/jdk.tgz" | tee "$B/record/labsjdk.sha256"
  tar xzf "$B/jdk/jdk.tgz" -C "$B/jdk/home" --strip-components=1
  rm -f "$B/jdk/jdk.tgz"
fi
[ -f "$B/jdk/home/release" ] && grep -E 'IMPLEMENTOR|JAVA_RUNTIME_VERSION' "$B/jdk/home/release" | tee "$B/record/labsjdk-release.txt"
# 5. the four jars of the oracle/graal#14751 reproducer (JvAll in 02-build-graalvm.sh): jvector 4.0.2 and its runtime dependencies, from Maven Central
mkdir -p "$B/jvall-jars"
for a in io/github/jbellis/jvector/4.0.2/jvector-4.0.2 org/agrona/agrona/1.20.0/agrona-1.20.0 org/apache/commons/commons-math3/3.6.1/commons-math3-3.6.1 org/yaml/snakeyaml/2.4/snakeyaml-2.4; do
  f=$B/jvall-jars/$(basename "$a").jar
  [ -s "$f" ] || curl -fsSL --retry 3 -o "$f" "https://repo1.maven.org/maven2/$a.jar"
done
(cd "$B/jvall-jars" && sha256sum ./*.jar) | tee "$B/record/jvall-jars.sha256"
# 6. the bindings: our own detached worktree of the commit the reference build used
if [ ! -e "$BWT/.git" ]; then git -C "$NWT" worktree add --detach "$BWT" "$WANT_PY"; fi
[ "$(git -C "$BWT" rev-parse HEAD | cut -c1-10)" = "$WANT_PY" ]
# 7. the engine jars of e353330c5c: com/arcadedb of the private m2 (about 114 MB); every other artifact comes from Central at build time
mkdir -p "$M2/com"
if [ ! -d "$M2/com/arcadedb" ]; then cp -a "$N/m2/repository/com/arcadedb" "$M2/com/arcadedb"; fi
check_trees
sha256sum "$ENGINE_JAR" | tee "$B/record/engine-jar.sha256"
cmp "$ENGINE_JAR" "$N/m2/repository/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar"
df -h "$B" | tail -1
echo "fetch done: graal $GRAAL_SHA, mx $MX_TAG, $JDK_FILE" | tee "$B/01.done"
