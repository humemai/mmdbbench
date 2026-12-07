#!/usr/bin/env bash
# Copy of run.sh + runmin.sh for main ea180479d7: jars-ea180479d7, --user added, fresh work dir per run under ~/build-scratch/schema-change-ea180479d7, bash instead of zsh.
# Outputs out/ea180479d7-<jdk>.txt (full, seed 42) and out/min-ea180479d7-<jdk>.txt for JDK 25 and 21.
D=$(cd "$(dirname "$0")" && pwd); J=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib; W0=$HOME/build-scratch/schema-change-ea180479d7; mkdir -p "$D/out" "$W0"
FILT='^WARNING\|^\[\|^\* \|^Execution without\|^The following cause\|^For more info\|^To disable\|^$\|^20[0-9][0-9]-'
for jdk in 25 21; do
  X=""; [ $jdk = 25 ] && X=-XX:+UseCompactObjectHeaders
  for p in full min; do
    W=$W0/$p-$jdk-$$; mkdir -p "$W"
    if [ $p = full ]; then PROG=SchemaChange; OUTF=$D/out/ea180479d7-$jdk.txt; A=(/wk "" 42); else PROG=Min; OUTF=$D/out/min-ea180479d7-$jdk.txt; A=(/wk); fi
    docker run --rm --name scd-ea180479d7-$p-$jdk --user "$(id -u):$(id -g)" -e HOME=/tmp --cpuset-cpus 12-15 -m 4g -v "$J":/alib:ro -v "$D":/w:ro -v "$W":/wk eclipse-temurin:$jdk-jdk \
      java -Xmx2g $X -cp '/alib/*' /w/$PROG.java "${A[@]}" 2>&1 | grep -v "$FILT" > "$OUTF"
    echo "$p $jdk done $(date +%T)"
  done
done
