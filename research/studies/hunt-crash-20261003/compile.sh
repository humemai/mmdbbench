#!/usr/bin/env bash
# compile.sh [lib] : compile the harness into ~/build-scratch/hunt-crash/cls (swap, so running containers keep their copy)
LD=${1:-$HOME/build-scratch/hunt-schema/lib-cecb}
W=$(cd "$(dirname "$0")" && pwd)
B=~/build-scratch/hunt-crash
mkdir -p $B/src; rm -rf $B/cls-new; mkdir -p $B/cls-new
cp $W/*.java $B/src/
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-11 -m 8g -e HOME=/w -v $B:/w -v $LD:/alib:ro -w /w eclipse-temurin:21-jdk \
  bash -c 'javac -nowarn -cp "/alib/*" -d /w/cls-new /w/src/*.java 2>&1 | grep -v "^Note"' | tee $B/compile.out
if grep -q "error" $B/compile.out; then echo "COMPILE FAILED, classes not swapped"; exit 1; fi
rm -rf $B/cls-old; [ -d $B/cls ] && mv $B/cls $B/cls-old; mv $B/cls-new $B/cls; ls $B/cls | wc -l
