#!/usr/bin/env bash
# Same probes against the engine jars of upstream main (ad9ebddead; d9faba8ca3 adds only time-series/DateUtils/comment changes).
set -u
R=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/vector-filter-topk-20261024
J=$HOME/build-scratch/p10654/jars-ad9ebddead
W=$HOME/build-scratch/vecfilter-20261024; mkdir -p $W; cd $W
java -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "$J/*" $R/ProbeMain.java $W/main-db
