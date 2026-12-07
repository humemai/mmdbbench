#!/usr/bin/env bash
set -u
R=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/vector-filter-topk-20261024
J=$HOME/build-scratch/p10654/jars-ad9ebddead
W=$HOME/build-scratch/vecfilter-20261024; rm -rf $W/issue-db; cd $W
java -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "$J/*" $R/IssueRepro.java $W/issue-db
