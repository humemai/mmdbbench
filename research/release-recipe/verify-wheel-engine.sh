#!/bin/bash
# Gate: the wheel carries the official engine. usage: verify-wheel-engine.sh <wheel> <version> [<work dir>]
# Checks: (1) every jar in the wheel (except our bridge jar and the JRE's jrt-fs.jar) is byte-identical to the one in
# arcadedata/arcadedb:<version>; (2) every arcadedb-* jar of the image is byte-identical to Maven Central's;
# (3) prints the image digest, the engine jar sha256, and the buildNumber (the upstream commit the engine was built from).
# Read-only apart from the work dir and one `docker create` (removed). Wrap in `taskset -c 4-5`.
set -uo pipefail
WHEEL="$(realpath "${1:?wheel}")"; V="${2:?version}"; W="${3:-$(mktemp -d $BUILD_SCRATCH/verify-wheel-XXXXXX)}"
FAILS=0; fail() { printf 'FAIL  %s\n' "$*"; FAILS=$((FAILS+1)); }; pass() { printf 'PASS  %s\n' "$*"; }
mkdir -p "$W/image-lib" "$W/wheel-x" "$W/maven"
docker image inspect "arcadedata/arcadedb:$V" >/dev/null 2>&1 || docker pull "arcadedata/arcadedb:$V" >/dev/null || { fail "cannot pull arcadedata/arcadedb:$V"; exit 1; }
printf 'image digest: %s\n' "$(docker image inspect "arcadedata/arcadedb:$V" --format '{{index .RepoDigests 0}}')"
CID=$(docker create "arcadedata/arcadedb:$V") && docker cp "$CID:/home/arcadedb/lib/." "$W/image-lib/" && docker rm -v "$CID" >/dev/null
(cd "$W/wheel-x" && unzip -q -o "$WHEEL")
n=0; bad=0
for j in "$W"/wheel-x/arcadedb_embedded/jars/*.jar; do
  b=$(basename "$j"); [ "$b" = arcadedb-python-bridge.jar ] && continue
  n=$((n+1)); cmp -s "$j" "$W/image-lib/$b" || { echo "differs from image or missing: $b"; bad=$((bad+1)); }
done
[ "$bad" -eq 0 ] && pass "$n wheel jars are byte-identical to the image's" || fail "$bad wheel jar(s) differ from the image"
m=0; badm=0
for f in "$W"/image-lib/arcadedb-*.jar; do
  b=$(basename "$f"); a=$(echo "$b" | sed -E 's/^(arcadedb-[a-z-]+[a-z])-[0-9].*/\1/')
  curl -fsS -o "$W/maven/$b" "https://repo1.maven.org/maven2/com/arcadedb/$a/$V/$b" || { echo "not on Maven Central: $b"; badm=$((badm+1)); continue; }
  m=$((m+1)); cmp -s "$f" "$W/maven/$b" || { echo "image jar differs from Maven Central: $b"; badm=$((badm+1)); }
done
[ "$badm" -eq 0 ] && pass "$m arcadedb jars of the image are byte-identical to Maven Central's" || fail "$badm arcadedb jar(s) differ from Maven Central"
E="$W/image-lib/arcadedb-engine-$V.jar"
printf 'engine jar sha256: %s\n' "$(sha256sum "$E" | cut -d' ' -f1)"
unzip -p "$E" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber|timestamp|branch)'
printf 'work dir: %s\n%d FAIL(s)\n' "$W" "$FAILS"; exit "$FAILS"
