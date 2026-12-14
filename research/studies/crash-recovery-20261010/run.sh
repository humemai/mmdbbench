#!/usr/bin/env bash
# run.sh [ROUNDS]: kill -9 the writer 3 times per arm (official 26.10.1, newest main), reopen and verify each time. JDK 25, cores 12-15.
S=$(cd "$(dirname "$0")" && pwd); ROUNDS=${1:-3}; mkdir -p "$S/out"
for arm in r26101:$HOME/build-scratch/lib-official-26.10.1 new:$HOME/build-scratch/jars-a7d931233d/arcadedb-lib; do
  for round in $(seq 1 $ROUNDS); do
    tag=${arm%%:*}-$round; W=$HOME/build-scratch/crash-rec-20261010/$tag; rm -rf $W; mkdir -p $W; lib=${arm#*:}
    base=(docker run --rm --cpuset-cpus 12-15 -m 4g --user $(id -u):$(id -g) -w /db -e HOME=/tmp -v $lib:/al:ro -v $S:/src:ro -v $W:/db --entrypoint java eclipse-temurin:25-jdk)
    jvm=(-Xmx2g -XX:+UseCompactObjectHeaders -Darcadedb.txWalFlush=2 --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*')
    name=crash-$tag
    docker rm -f -v $name >/dev/null 2>&1
    docker run -d --name $name --cpuset-cpus 12-15 -m 4g --user $(id -u):$(id -g) -w /db -e HOME=/tmp -v $lib:/al:ro -v $S:/src:ro -v $W:/db --entrypoint java eclipse-temurin:25-jdk "${jvm[@]}" /src/CrashLifecycle.java write /db/d > /dev/null
    for i in $(seq 1 300); do docker logs $name 2>&1 | grep -q READY-TO-KILL && break; sleep 1; done
    sleep $((8 + round * 3))
    docker kill -s KILL $name > /dev/null
    docker logs $name 2>&1 | grep "^WM " | tail -1 | awk '{print $2}' > $W/wm
    wm=$(cat $W/wm)
    "${base[@]}" "${jvm[@]}" /src/CrashLifecycle.java verify /db/d $wm > $S/out/$tag.txt 2> $S/out/$tag.err
    docker rm -f -v $name >/dev/null 2>&1
    rm -rf $W
  done
done
for f in "$S"/out/*.txt; do echo "== $(basename $f .txt)"; grep -E "^engine|RESULT|Exception" $f | cut -c1-360; done
