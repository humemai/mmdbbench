#!/usr/bin/env bash
# usage: run_it.sh WORKTREE LOG IT_LIST
# Builds postgresw and what it needs (verify, nothing installed into ~/.m2) and runs the named integration tests.
set -u
worktree=$1 log=$2 its=$3
mkdir -p "$(dirname "$log")"
cd "$worktree" || exit 2
start=$(date +%s)
flock -s $BUILD_SCRATCH/laptop-timed.lock \
  env JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 MAVEN_OPTS=-Xmx2g JAVA_TOOL_OPTIONS=-Xmx3g \
  nice -n 10 ./mvnw -B -ntp -pl postgresw -am verify -DskipTests -DskipITs=false \
  -Dit.test="$its" -Dfailsafe.failIfNoSpecifiedTests=false -Dmaven.javadoc.skip=true >"$log" 2>&1
rc=$?
echo "$(basename "$log"): rc=$rc after $(( $(date +%s) - start )) s at $(git rev-parse HEAD)"
grep -E 'Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+|BUILD (SUCCESS|FAILURE)|<<< (FAILURE|ERROR)|COMPILATION ERROR|^\[ERROR\] /' "$log" | tail -n 25
grep -c '^RESULT|' "$log"
