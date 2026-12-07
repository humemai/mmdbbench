#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. run-java.sh SHA JDK MODE ROOT ARG: runs Ref.java in docker (cores 4-7) with the jars of SHA.
S=$1; J=$2; shift 2; D=$(cd "$(dirname "$0")" && pwd)
exec docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 4-7 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" -v "$D/work-$S-$J:/r" \
  eclipse-temurin:$J-jdk nice -n 10 java -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*" /work/Ref.java "$@"
