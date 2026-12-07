#!/usr/bin/env bash
# APPROVED by the user 2026-10-30 10:10 KST, queued as MEASURE lines fixture5397-jdk21/25. Isolated run of justinblethrow-cloud's vector-lifecycle-5397 fixture
# on the engine jars we already built (arcadedb 313f23e234). Usage: run_fixture.sh <prep|image|run> [21|25] [smoke|main]
#   prep : fetch the fixture through the GitHub API into the scratch dir, verify the pinned hashes, make the pinned source clone and classpath file (host, no fixture code runs)
#   image: build the python+git+JDK images (NETWORK, distro packages only; run once by hand, never from the queue)
#   run  : run the fixture in a container: --network none, read-only mounts, cores 14,15, 6 GB
set -euo pipefail
export SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-/run/user/1000/gcr/.ssh}
W=$BUILD_SCRATCH/fixture-5397
FIX_SHA=d8bb90a91ea7567ff7dadc8205faa19af717e353
ENG_SHA=313f23e234468eb109da727d5bd88a446a009201
JARS=$BUILD_SCRATCH/jars-313f23e234
CLONE_FROM=$REPOS/humemai/arcadedb-embedded-python  # full clone with ArcadeData/arcadedb history (2026-10-30: arcadedb-main-33e4747 is a partial clone, git clone --local from it fails on missing blobs)
# pinned by us (from the reviewed bytes), independent of his SHA256SUMS
H_JAVA=983680e0c5c0792c958db18a60919a1595d1ea86bbbdc40af248a46df3ded2f3
H_RUN=e7945416845be98c663be82c3867425ec9d731c081e6b582c7e1374499dadf9b
cmd=${1:?prep|image|run}

prep() {
  mkdir -p "$W/fixture"
  for f in portable_run.py VectorLifecycleProbe.java README.md RESULTS.md SHA256SUMS; do
    [ -e "$W/fixture/$f" ] || gh api "repos/justinblethrow-cloud/arcadedb/contents/examples/vector-lifecycle-5397/$f?ref=$FIX_SHA" --jq .content | base64 -d > "$W/fixture/$f"
  done
  printf '%s  %s\n' "$H_JAVA" "$W/fixture/VectorLifecycleProbe.java" "$H_RUN" "$W/fixture/portable_run.py" | sha256sum -c -
  grep -q "^commit: $ENG_SHA" "$JARS/BUILD-INFO.txt"
  if [ ! -d "$W/arcadedb-src/.git" ]; then
    git clone --local --no-checkout "$CLONE_FROM" "$W/arcadedb-src"
    git -C "$W/arcadedb-src" checkout --detach "$ENG_SHA"
  fi
  [ "$(git -C "$W/arcadedb-src" rev-parse HEAD)" = "$ENG_SHA" ]
  mkdir -p "$W/arcadedb-src/engine/target"
  cp -n "$JARS/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar" "$W/arcadedb-src/engine/target/"
  # container paths: jars are mounted at /jars; the runner prepends the engine jar itself
  ls "$JARS/arcadedb-lib" | grep -v '^arcadedb-' | sed 's|^|/jars/|' | paste -sd: - > "$W/runtime-dependencies.classpath"
  wc -c "$W/runtime-dependencies.classpath"
}

image() {  # network is used here only for apt (python3, git); no fixture, no Maven
  for v in 21 25; do
    printf 'FROM eclipse-temurin:%s-jdk\nRUN apt-get update && apt-get install -y --no-install-recommends python3 git && rm -rf /var/lib/apt/lists/*\n' "$v" \
      | docker build -t "fixture5397-jdk$v" -
  done
}

run() {
  v=${2:?21|25}; scale=${3:-smoke}
  out="out-jdk$v-$scale-$(date +%Y%m%d-%H%M%S)"
  docker image inspect "fixture5397-jdk$v" > /dev/null
  [ -f "$W/runtime-dependencies.classpath" ]
  mkdir -p "$W/scratch"
  docker run --rm --name "fixture5397-$v-$scale" --network none --read-only --tmpfs /tmp:rw,size=1g \
    --cpuset-cpus 14,15 --memory 6g --memory-swap 6g --pids-limit 512 --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -e GIT_OPTIONAL_LOCKS=0 \
    -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0='*' \
    -v "$W/fixture:/fixture:ro" -v "$W/arcadedb-src:/src:ro" -v "$JARS/arcadedb-lib:/jars:ro" \
    -v "$W/runtime-dependencies.classpath:/deps.classpath:ro" -v "$W/scratch:/scratch" \
    "fixture5397-jdk$v" \
    python3 -I /fixture/portable_run.py --source /src --dependencies /deps.classpath --output "/scratch/$out" \
      --scale "$scale" --java /opt/java/openjdk/bin/java > "$W/scratch/$out.log" 2>&1
  tail -3 "$W/scratch/$out.log"
  test -f "$W/scratch/$out/RESULT.json"
}

case "$cmd" in prep) prep ;; image) image ;; run) run "$@" ;; *) echo "usage" >&2; exit 2 ;; esac
