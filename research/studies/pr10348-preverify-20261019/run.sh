#!/usr/bin/env bash
# REMOVE WHEN: PR #10348 (case A of our #10317) is merged and verified. SchemaRefusal.java (fresh-code-20261019) on the head and on main 6d7e4400a3, JDK 25 and 21, cores 8-9.
P=$(cd "$(dirname "$0")" && pwd); SRC=$P/../fresh-code-20261019; H=65f4b9486d; M=6d7e4400a3; RUN=39202306710; L=$HOME/build-scratch/jars-$H/arcadedb-lib
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
for B in $H $M; do for J in 25 21; do X=""; [ $J = 25 ] && X="-XX:+UseCompactObjectHeaders"; D=$(mktemp -d ~/build-scratch/pv10348-XXXX); F=$P/out-$B-$J.txt
  docker run --rm --cpuset-cpus 8-9 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v $HOME/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v $SRC:/src:ro \
    eclipse-temurin:$J-jdk java -Xmx2g $X -cp '/alib/*' /src/SchemaRefusal.java /d 2>&1 | grep -a -o "RESULT.*" > "$F"
  rm -rf "$D"; grep -q "C: the same DROP TYPE" "$F" && grep -q "after reopen" "$F" || echo "INCOMPLETE $F"; echo "$B jdk$J: $(grep -c 'SCHEMA CHANGED ANYWAY' $F) 'SCHEMA CHANGED ANYWAY' lines"
done; done
echo PV10348-DONE
