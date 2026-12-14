#!/usr/bin/env bash
# bisect.sh: bisect the upstream engine commit that makes example 21 (probe) restore a GAV with nodeCount=0 on reopen.
# Candidates: e5040d0339 ("Set release version to 26.10.2", PyPI 26.10.2 passes example 21) plus the upstream first-parent commits touching engine/src/main after it, up to b061c8904a (the last commit before the 26.11.1-SNAPSHOT image of 2026-10-19T20:28Z; its engine jar already FAILs the probe, so the regression is in this range, not in the 3 days after).
# Each probe: engine jar built from `git archive` of the commit (docker maven -pl engine -am, via quiet_build.sh), swapped into a hardlinked copy of the synced wheel's unpacked tree, example probe at 50k scale (67,500 nodes).
set -u
REPO=$REPOS/humemai/arcadedb-embedded-python; R=$REPO/.notes/bench/repros/gav-restore-7f65a6e642; B=$HOME/build-scratch/gav-bisect; mkdir -p $B
LOG=$R/logs/bisect.log; exec >> $LOG 2>&1
say() { echo "== $(date +%T) $*"; }
WHL=$(ls $HOME/build-scratch/sync-7f65a6e642/*.whl)
[ -d $B/wheel ] || { mkdir -p $B/wheel; unzip -q "$WHL" -d $B/wheel; }
mapfile -t L < <(git -C $REPO rev-parse e5040d0339; git -C $REPO log --first-parent --reverse --format=%H e5040d0339..b061c8904a -- engine/src/main)
say "candidates: ${#L[@]}"; for i in "${!L[@]}"; do echo "  [$i] $(git -C $REPO log -1 --format='%h %cI %s' ${L[$i]} | cut -c1-150)"; done
probe() { # probe LABEL ENGINE_JAR -> prints PASS/FAIL
  local lab=$1 jar=$2 W=$B/w-$1
  rm -rf $W; cp -al $B/wheel $W; rm -f $W/arcadedb_embedded/jars/arcadedb-engine-*.jar; cp "$jar" $W/arcadedb_embedded/jars/arcadedb-engine-26.11.1-SNAPSHOT.jar
  local S=$B/run-$lab; rm -rf $S; mkdir -p $S
  ( cd $S && PYTHONPATH=$W uv run --no-project --python 3.12 --with jpype1 python $R/ex21_probe.py --db-path $S/db --base-cities 50000 --regions 40 --stale-growth-cities 12500 --sync-growth-cities 5000 ) > $R/logs/bisect_$lab.log 2>&1
  local res; res=$(grep -h 'PROBE RESULT' $R/logs/bisect_$lab.log | tail -n 1 | sed 's/.*RESULT=//'); [ -n "$res" ] || res=ERROR
  echo "$lab $res $(grep -h 'PROBE restored' $R/logs/bisect_$lab.log | cut -c1-120)" >> $R/logs/bisect.results; rm -rf $S $W; echo $res
}
build() { # build SHA -> path of engine jar
  local sha=$1; local s=${1:0:10}; local SRC=$B/src-$s
  if [ ! -f $B/engine-$s.jar ]; then
    rm -rf $SRC; mkdir -p $SRC $B/home; git -C $REPO archive $sha | tar -x -C $SRC
    $REPO/.notes/bench/tools/quiet_build.sh docker run --rm --name gavbis-$s --cpuset-cpus 4-15 -m 12g --user "$(id -u):$(id -g)" -e HOME=/tmp/h \
      -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx6g" -v $B/home:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src maven:3.9-eclipse-temurin-21 \
      ./mvnw -q -B -DskipTests -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -DbuildNumber=$sha -pl engine -am package > $R/logs/build_$s.log 2>&1
    cp $(ls $SRC/engine/target/arcadedb-engine-*.jar | grep -v 'sources\|tests\|javadoc' | head -1) $B/engine-$s.jar || { say "BUILD FAILED $s"; return 1; }
    rm -rf $SRC
  fi
  echo $B/engine-$s.jar
}
say "step 0: the published 26.11.1-SNAPSHOT image engine jar"
docker rm -f -v gavbis-img >/dev/null 2>&1; c=$(docker create arcadedata/arcadedb:26.11.1-SNAPSHOT); docker cp $c:/home/arcadedb/lib/arcadedb-engine-26.11.1-SNAPSHOT.jar $B/engine-image.jar; docker rm -v $c >/dev/null
say "image-engine: $(probe image $B/engine-image.jar)"
say "26.10.2-image-engine: $(probe v26102 $HOME/build-scratch/gav-restore-dbs/libs/lib-26.10.2/arcadedb-engine-26.10.2.jar)"
lo=0; hi=$(( ${#L[@]} - 1 ))
t() { local j; j=$(build ${L[$1]}) || return 9; probe c$1-${L[$1]:0:10} $j; }
say "lo [$lo] ${L[$lo]:0:10}"; r=$(t $lo); say "lo -> $r"; [ "$r" = PASS ] || { say "RANGE START NOT GOOD ($r): extend the range backwards"; exit 1; }
say "hi [$hi] ${L[$hi]:0:10}"; r=$(t $hi); say "hi -> $r"; [ "$r" = FAIL ] || { say "RANGE END NOT BAD ($r)"; exit 1; }
while [ $((hi - lo)) -gt 1 ]; do
  mid=$(( (lo + hi) / 2 )); say "mid [$mid] ${L[$mid]:0:10}"; r=$(t $mid); say "mid -> $r"
  case $r in PASS) lo=$mid;; FAIL) hi=$mid;; *) say "indeterminate ($r) at $mid: stop"; exit 2;; esac
done
say "FIRST BAD COMMIT: $(git -C $REPO log -1 --format='%H %cI %s' ${L[$hi]})"
say "LAST GOOD COMMIT:  $(git -C $REPO log -1 --format='%H %cI %s' ${L[$lo]})"
say "BISECT-DONE"
