#!/usr/bin/env bash
# REMOVE WHEN: the held-row finding is filed and closed. My re-run of ../P10170_HeldRowDeleted.java: main ffc4de1c4c (with #10185), main a759246daa (before it), 26.10.2 e5040d0339; JDK 25 and 21; cores 12-15.
set -u
H=$(cd "$(dirname "$0")" && pwd); F=$(cd "$H/.." && pwd)
for sha in ffc4de1c4c a759246daa e5040d0339; do for jdk in 25 21; do
  FL=""; [ $jdk = 25 ] && FL=-XX:+UseCompactObjectHeaders
  docker run --rm --name fc18-me-$$ --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -e HOME=/tmp -w /tmp \
    -v "$HOME/build-scratch/jars-$sha/arcadedb-lib:/alib:ro" -v "$F:/work:ro" eclipse-temurin:$jdk-jdk \
    java -Xmx1g $FL -Dpolyglot.engine.WarnInterpreterOnly=false -cp "/alib/*" /work/P10170_HeldRowDeleted.java /tmp/db 2>/dev/null > "$H/out/held-$sha-jdk$jdk.txt"
  echo "== $sha jdk$jdk: $(grep -c 'BAD\|actual=' "$H/out/held-$sha-jdk$jdk.txt") cases, $(grep -m1 SUMMARY "$H/out/held-$sha-jdk$jdk.txt")"
done; done
