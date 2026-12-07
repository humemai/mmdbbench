#!/usr/bin/env bash
# jfrtop.sh FILE.jfr [TOP] [THREAD_SUBSTR]: top self and inclusive frames of jdk.ExecutionSample (container java 25, cores 10-11).
f=$(readlink -f "$1"); d=$(dirname "$f"); b=$(basename "$f" .jfr)
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 10-11 -m 2g -v "$d:/o" eclipse-temurin:25-jdk jfr print --json --stack-depth 64 --events jdk.ExecutionSample /o/$b.jfr > $HOME/build-scratch/perf-hot-20261013/tmp/$b.json
python3 "$(dirname "$0")/src/jfr_hot.py" $HOME/build-scratch/perf-hot-20261013/tmp/$b.json "${2:-25}" "${3:-}" > "$d/$b.hot.txt"
