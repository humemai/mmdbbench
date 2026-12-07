#!/usr/bin/env zsh
# usage: run.sh jarsdir jdkimage tag
J=$1; IMG=$2; TAG=$3
HERE=${0:A:h}
for M in SYNCHRONOUS ASYNCHRONOUS; do
docker run --rm --name gvs-$TAG-$M --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 3g -v $J:/alib:ro -v $HERE:/work $IMG \
  java -Xmx2g -XX:+UseCompactObjectHeaders -cp "/alib/*" /work/Gav.java $M $4 > $HERE/out/$TAG$4-$M.txt 2>&1
done
