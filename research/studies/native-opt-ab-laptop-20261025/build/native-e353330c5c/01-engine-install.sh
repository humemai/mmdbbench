#!/usr/bin/env bash
# Step 1: install the ArcadeDB engine modules of upstream e353330c5c (26.11.1-SNAPSHOT) into a private Maven repo, m2/repository.
# Runs through quiet_build: MEASURE=0 NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=8-15 bash tools/quiet_build.sh bash <this file>
set -euo pipefail
B=$BUILD_SCRATCH/native-e353330c5c
WT=$BUILD_SCRATCH/wt-arcadedb-e353330c5c
G=$BUILD_SCRATCH/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
WANT=e353330c5c802419c58aa6590c0ac45a997caa51
[ "$(git -C "$WT" rev-parse HEAD)" = "$WANT" ] || { echo "engine worktree is not at $WANT" >&2; exit 1; }
[ -z "$(git -C "$WT" status --porcelain --untracked-files=no)" ] || { echo "engine worktree has tracked changes" >&2; exit 1; }
grep -q 'GRAALVM_VERSION=.*25.4.4' "$G/release" || grep -q '25.4.4' "$G/release" || { echo "GraalVM release file does not say 25.4.4" >&2; exit 1; }
export JAVA_HOME=$G PATH=$G/bin:$PATH
mkdir -p "$B/m2" "$B/logs"
cd "$WT"
MODS=engine,network,server,integration,console,postgresw,redisw,bolt,graphql,mcp
./mvnw -B --no-transfer-progress -DskipTests -Dmaven.repo.local="$B/m2/repository" -pl "$MODS" -am install > "$B/logs/01-engine-install.log" 2>&1 || { tail -n 60 "$B/logs/01-engine-install.log" >&2; exit 1; }
VER=$(sed -n 's:.*<version>\(.*\)</version>.*:\1:p' pom.xml | sed -n 1p)
echo "$WANT" > "$B/ENGINE-COMMIT.txt"
for a in engine network server integration console postgresw redisw bolt graphql mcp; do
  j=$(ls "$B/m2/repository/com/arcadedb/arcadedb-$a/$VER/"arcadedb-$a-$VER*.jar 2>/dev/null | grep -v -e sources -e javadoc -e tests | head -1)
  [ -n "$j" ] || { echo "arcadedb-$a $VER is not in the private m2" >&2; exit 1; }
done
sha256sum "$B/m2/repository/com/arcadedb/arcadedb-engine/$VER/arcadedb-engine-$VER.jar" | tee "$B/engine-jar.sha256"
echo "engine install done: $VER from $WANT" | tee "$B/01.done"
