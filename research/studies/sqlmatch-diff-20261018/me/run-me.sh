#!/usr/bin/env bash
# REMOVE WHEN: the SQL MATCH candidates are filed and closed. My own re-run of repro/Cand1.java and Cand2.java: main ffc4de1c4c and 26.10.2 e5040d0339, JDK 25 and 21, cores 12-15.
set -u
F=$(cd "$(dirname "$0")/../repro" && pwd); O=$(cd "$(dirname "$0")" && pwd)/out; mkdir -p "$O"
for sha in ffc4de1c4c e5040d0339; do for jdk in 25 21; do for c in Cand1 Cand2; do
  FL=""; [ $jdk = 25 ] && FL=-XX:+UseCompactObjectHeaders
  docker run --rm --name smd-me-$$ --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -e HOME=/work \
    -v "$HOME/build-scratch/jars-$sha/arcadedb-lib:/alib:ro" -v "$F:/work:ro" eclipse-temurin:$jdk-jdk \
    java -Xmx1g $FL -cp "/alib/*" /work/$c.java 100 > "$O/$c-$sha-jdk$jdk.txt" 2>&1
  echo "== $c $sha jdk$jdk"; grep -E "rows=" "$O/$c-$sha-jdk$jdk.txt" | cut -c1-150
done; done; done
