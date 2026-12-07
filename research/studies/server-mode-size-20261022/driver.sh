#!/usr/bin/env bash
# detached driver: build the two native variants one after the other (the memory gate would serialise them anyway), then finalize
R=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/server-mode-size-20261022
bash $R/build-variant.sh without
bash $R/build-variant.sh with
[ -x $R/finalize.sh ] && bash $R/finalize.sh
echo done > $HOME/build-scratch/native-lib/server-size/driver.done
