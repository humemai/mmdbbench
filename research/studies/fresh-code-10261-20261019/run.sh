#!/bin/bash
# REMOVE WHEN: the #10261 column-constraint probe is filed upstream and closed.
# usage: run.sh <jarsdir> <jdk 21|25> <outname> [filter]
J=$1; V=$2; O=$3; F=$4
D=$(cd "$(dirname "$0")" && pwd)
docker run --rm -v ~/build-scratch/fresh-10261:/data eclipse-temurin:25-jdk rm -rf /data/$O
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp --cpuset-cpus 10-11 -m 3g -v $J:/alib:ro -v $D:/work:ro -v ~/build-scratch/fresh-10261:/data -w /work eclipse-temurin:$V-jdk java -Xmx2g -cp "/alib/*" ${P:-Probe}.java /data/$O $F > ~/build-scratch/fresh-10261/$O.out 2>&1
