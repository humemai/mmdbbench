#!/usr/bin/env bash
# run.sh JARTAG(main|rel) MODE(idx|noidx) [QUERIES]  -> out/<tag>_<mode>.jsonl ; Java in docker on cores 12-15, 2g
set -eu
F=$(cd "$(dirname "$0")" && pwd)
case $1 in main) LIB=$HOME/build-scratch/jars-6919aa3cec/arcadedb-lib;; rel) LIB=$HOME/build-scratch/jars-26101/arcadedb-lib;; *) LIB=$HOME/build-scratch/jars-$1/arcadedb-lib;; esac   # or a sha10
Q=${3:-data/queries.jsonl}
awk '/MemAvailable/ {if ($2 < 12*1048576) {print "LOW MEM"; exit 1}}' /proc/meminfo
D=(docker run --rm --name smd-$1-$2 --user "$(id -u):$(id -g)" --cpuset-cpus ${CPUS:-12-15} -m 2g -e HOME=/work -v "$LIB:/alib:ro" -v "$F:/work" -w /work)
[ -f cls/Run.class ] && [ cls/Run.class -nt src/Run.java ] || "${D[@]}" eclipse-temurin:25-jdk javac -nowarn -cp "/alib/*" -d /work/cls /work/src/Run.java 2>&1 | grep -v '^Note' || true
"${D[@]}" eclipse-temurin:25-jdk java -Xmx1g -XX:+UseCompactObjectHeaders -cp "/alib/*:/work/cls" Run /work/db_$1_$2 /work/data/data.json $2 /work/$Q /work/out/$1_$2${4:-}.jsonl
rm -rf "$F/db_$1_$2"
