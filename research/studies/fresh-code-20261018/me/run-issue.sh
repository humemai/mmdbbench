#!/usr/bin/env bash
# REMOVE WHEN: the held-row issue is filed and closed. Runs HeldRowsAfterWrite.java on main ffc4de1c4c, main a759246daa, 26.10.2 e5040d0339; JDK 25 and 21; cores 12-15 -> out/issue-<sha>-jdk<J>.txt
set -u
H=$(cd "$(dirname "$0")" && pwd)
for sha in ffc4de1c4c a759246daa e5040d0339; do for jdk in 25 21; do
  FL=""; [ $jdk = 25 ] && FL=-XX:+UseCompactObjectHeaders
  docker run --rm --name fc18-iss-$$ --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -e HOME=/tmp -w /tmp \
    -v "$HOME/build-scratch/jars-$sha/arcadedb-lib:/alib:ro" -v "$H:/work:ro" eclipse-temurin:$jdk-jdk \
    java -Xmx1g $FL -Dpolyglot.engine.WarnInterpreterOnly=false -cp "/alib/*" /work/HeldRowsAfterWrite.java 2>/dev/null | grep -- ' -> ' > "$H/out/issue-$sha-jdk$jdk.txt"
  echo "== $sha jdk$jdk"; cut -c1-150 "$H/out/issue-$sha-jdk$jdk.txt"
done; done
