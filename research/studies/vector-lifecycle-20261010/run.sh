#!/usr/bin/env bash
# run.sh: VectorReopenCost on official 26.10.1 and the newest main jars, JDK 25, three configs, through docker (cores 12-15, 4g).
S=$(cd "$(dirname "$0")" && pwd); mkdir -p "$S/out" ~/build-scratch/vec-lifecycle-20261010
for cfg in EUCLIDEAN:NONE EUCLIDEAN:INT8 COSINE:NONE; do
  for arm in r26101:$HOME/build-scratch/lib-official-26.10.1 new:$HOME/build-scratch/jars-a7d931233d/arcadedb-lib; do
    tag=${cfg//:/-}.${arm%%:*}; W=~/build-scratch/vec-lifecycle-20261010/$tag; rm -rf $W; mkdir -p $W
    docker run --rm --cpuset-cpus 12-15 -m 4g --user $(id -u):$(id -g) -w /db -e HOME=/tmp -v ${arm#*:}:/al:ro -v $S:/src:ro \
      -v $HOME/bench-data/dense:/data/dense:ro -v $W:/db --entrypoint java eclipse-temurin:25-jdk -Xmx2g -XX:+UseCompactObjectHeaders \
      --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*' /src/VectorReopenCost.java /db ${cfg%%:*} ${cfg##*:} \
      > $S/out/$tag.txt 2> $S/out/$tag.err
    rm -rf $W
  done
done
for f in "$S"/out/*.txt; do echo "== $(basename $f .txt)"; grep -E "^engine|RESULT|Exception" $f | cut -c1-330; done
