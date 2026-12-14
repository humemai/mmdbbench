#!/usr/bin/env bash
# 26.11.1 dress rehearsal: build the candidate pair (server image + wheel + dbbench image)
# from CI jars of upstream main + origin/main bindings. Cores 12-15 only.
set -euo pipefail
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
W=$BUILD_SCRATCH/rehearsal-2611
SHA=${1:?sha}; RUN=${2:?ci run id}; S9=${SHA:0:9}
R=humemai/arcadedb-embedded-python
OFF=$BUILD_SCRATCH/repin-official-26101
CPU=12-15
say() { echo "[$(date -Is)] $*"; }

# 1. jars
if [ ! -d $W/lib-ci ]; then
  rm -rf $W/dl; mkdir -p $W/dl
  gh run download $RUN -R $R -n arcadedb-lib -D $W/dl
  LIBDIR=$(dirname "$(find $W/dl -name 'arcadedb-engine-*.jar' | head -1)")
  mv "$LIBDIR" $W/lib-ci
fi
N=$(ls $W/lib-ci/*.jar | wc -l); say "ci jars: $N"
ls $W/lib-ci/arcadedb-ha-raft-*-shaded.jar 2>/dev/null && { say "ABORT: ha-raft shaded jar present"; exit 1; } || true
GOT=$(python3 - $W/lib-ci <<'PY'
import sys, zipfile, glob
j = [p for p in glob.glob(sys.argv[1] + "/arcadedb-engine-*.jar") if "sources" not in p and "tests" not in p][0]
p = zipfile.ZipFile(j).read("com/arcadedb/arcadedb.properties").decode()
print(next(l.split("=",1)[1].strip() for l in p.splitlines() if l.strip().startswith("buildNumber")))
PY
)
[ "$GOT" = "$SHA" ] || { say "ABORT: ci jars buildNumber $GOT != $SHA"; exit 1; }
say "ci jars verified at $S9"
# jar-set diff against the official 26.10.1 set (names without version)
norm() { ls "$1" | sed -E 's/-[0-9][0-9.]*(-SNAPSHOT)?(-[a-z]+)?\.jar$/\2.jar/' | sort; }
diff <(norm $OFF/lib-official) <(norm $W/lib-ci) > $W/jarset.diff || true
say "jar-set diff vs 26.10.1 official: $(grep -c '^[<>]' $W/jarset.diff || true) lines (see jarset.diff)"

# 2. server image: upstream's assembly (bin, config) from the 26.10.1 pair, lib swapped for the CI jars
IMG=arcadedb-c25:rehearsal-$S9
rm -rf $W/c25; mkdir -p $W/c25/ctx
cp -a $OFF/c25/ctx/arcadedb-assembly $W/c25/ctx/arcadedb-assembly
rm -rf $W/c25/ctx/arcadedb-assembly/lib $W/c25/ctx/arcadedb-assembly/databases/* $W/c25/ctx/arcadedb-assembly/log/* 2>/dev/null || true
mkdir -p $W/c25/ctx/arcadedb-assembly/lib
cp -a $W/lib-ci/*.jar $W/c25/ctx/arcadedb-assembly/lib/
cp $OFF/c25/ctx/Dockerfile $W/c25/ctx/Dockerfile
say "docker build $IMG"
docker build -q --cpuset-cpus $CPU -t "$IMG" --label "org.opencontainers.image.revision=$SHA" \
  --label "org.humemai.source=ci-run-$RUN" $W/c25/ctx > $W/server-image.log 2>&1 || { tail -30 $W/server-image.log; say "ABORT: server image build failed"; exit 1; }
ISHA=$(docker run --rm --entrypoint sh "$IMG" -c 'cat /home/arcadedb/lib/arcadedb-engine-*.jar' | python3 -c "
import sys, zipfile, io
z=zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())); p=z.read('com/arcadedb/arcadedb.properties').decode()
print(next(l.split('=',1)[1].strip() for l in p.splitlines() if l.strip().startswith('buildNumber')))")
[ "$ISHA" = "$SHA" ] || { say "ABORT: image jars $ISHA"; exit 1; }
docker run --rm --entrypoint sh "$IMG" -c 'java -version' 2>&1 | head -2
say "server image $IMG verified"

# 3. wheel from origin/main bindings + CI jars, version 26.11.1 (build copy only)
cd $W/wt
git checkout -q -f -- pom.xml
sed -i 's#<version>26.11.1-SNAPSHOT</version>#<version>26.11.1</version>#' pom.xml
rm -rf bindings/python/local-jars/lib; mkdir -p bindings/python/local-jars/lib
cp -a $W/lib-ci/*.jar bindings/python/local-jars/lib/
H=$(find bindings/python/local-jars/lib -maxdepth 1 -name "*.jar" -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}')
cd bindings/python
DESC="ArcadeDB embedded multi-model database with bundled JRE - no Java installation required"
ARGS=(--cpuset-cpus $CPU --memory 6g --platform linux/amd64 --build-arg PYTHON_VERSION=3.12 --build-arg PACKAGE_NAME=arcadedb-embedded
  --build-arg PACKAGE_DESCRIPTION="$DESC" --build-arg ARCADEDB_TAG=26.10.1 --build-arg TARGET_PLATFORM=linux-x64
  --build-arg USE_LOCAL_JARS=1 --build-arg LOCAL_JARS_HASH=$H -f scripts/Dockerfile.build)
say "wheel export build"
docker build "${ARGS[@]}" --target export -t rehearsal-python-package-export:$S9 ../.. > $W/wheel-build.log 2>&1 \
  || { tail -40 $W/wheel-build.log; say "ABORT: wheel export build failed"; exit 1; }
rm -rf $W/wheel; mkdir -p $W/wheel
CID=$(docker create rehearsal-python-package-export:$S9); docker cp $CID:/build/dist/. $W/wheel/; docker rm -v $CID >/dev/null
WHL=$(ls $W/wheel/*.whl | head -1); say "wheel $WHL"; sha256sum "$WHL"
python3 - "$WHL" "$SHA" <<'PY'
import sys, zipfile, io
z = zipfile.ZipFile(sys.argv[1])
jar = next(n for n in z.namelist() if "/jars/arcadedb-engine-" in n and n.endswith(".jar"))
p = zipfile.ZipFile(io.BytesIO(z.read(jar))).read("com/arcadedb/arcadedb.properties").decode()
got = next(l.split("=",1)[1].strip() for l in p.splitlines() if l.strip().startswith("buildNumber"))
print("wheel jars buildNumber", got[:9]); sys.exit(0 if got == sys.argv[2] else 1)
PY
say "wheel tester build (bindings test suite in docker)"
if docker build "${ARGS[@]}" --target tester -t rehearsal-python-package-tester:$S9 ../.. > $W/wheel-tester.log 2>&1; then
  say "tester target PASSED"
else
  say "tester target FAILED (see wheel-tester.log)"; tail -60 $W/wheel-tester.log
fi
git -C $W/wt checkout -q -f -- pom.xml

# 4. dbbench image with the candidate wheel, under its own tag; the shared tag is restored
cd $W/wt/benchmarks/experiments
ORIG=$(docker images -q dbbench:arcadedb)
say "dbbench:arcadedb before = $ORIG"
BENCH_ALLOW_DEV=1 ARCADEDB_WHEEL="$WHL" ./build_images.sh arcadedb > $W/dbbench-image.log 2>&1 || { tail -30 $W/dbbench-image.log; say "ABORT: dbbench image build failed"; [ -n "$ORIG" ] && docker tag $ORIG dbbench:arcadedb; exit 1; }
docker tag dbbench:arcadedb rehearsal-dbbench-arcadedb:$S9
[ -n "$ORIG" ] && docker tag $ORIG dbbench:arcadedb
say "dbbench image rehearsal-dbbench-arcadedb:$S9 = $(docker images -q rehearsal-dbbench-arcadedb:$S9); dbbench:arcadedb restored to $(docker images -q dbbench:arcadedb)"
echo "PAIR_IMAGE=$IMG"; echo "PAIR_WHEEL=$WHL"; echo "PAIR_SHA=$SHA"
say BUILD-DONE
