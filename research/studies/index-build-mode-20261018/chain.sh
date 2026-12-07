#!/usr/bin/env bash
# REMOVE WHEN: the index build mode measurement is filed or dropped. Sequential on cores 4-7.
cd "$(dirname "$0")"
./run.sh cdaade99c1 6000000 8 3 DEFAULT,SORTED,SORTED_P4
./run.sh e5040d0339 6000000 8 3 DEFAULT,SORTED,SORTED_P4
PROG=IndexBuildModesDefault ./run.sh 26101 6000000 8 3 DEFAULT
echo IBM-CHAIN-DONE
