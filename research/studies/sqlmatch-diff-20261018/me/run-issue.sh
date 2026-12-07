#!/usr/bin/env bash
# REMOVE WHEN: the SQL MATCH issues are filed and closed. Runs the two issue repros on main ffc4de1c4c and 26.10.2 e5040d0339, JDK 25 and 21, cores 12-15 -> out/<Class>-<sha>-jdk<J>.txt
set -u
H=$(cd "$(dirname "$0")" && pwd)
for c in MatchReverseEdgeType MatchDepthPrefetch; do for sha in ffc4de1c4c e5040d0339; do for jdk in 25 21; do
  FL=""; [ $jdk = 25 ] && FL=-XX:+UseCompactObjectHeaders
  docker run --rm --name smd-iss-$$ --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -e HOME=/tmp -w /tmp \
    -v "$HOME/build-scratch/jars-$sha/arcadedb-lib:/alib:ro" -v "$H:/work:ro" eclipse-temurin:$jdk-jdk \
    java -Xmx1g $FL -Dpolyglot.engine.WarnInterpreterOnly=false -cp "/alib/*" /work/$c.java 2>/dev/null | grep -v '^WARNING' > "$H/out/$c-$sha-jdk$jdk.txt"
  echo "== $c $sha jdk$jdk"; grep -E -- "->|PREFETCH|SCAN WITH|depth >=" "$H/out/$c-$sha-jdk$jdk.txt" | grep -v MATCH | cut -c1-160
done; done; done
