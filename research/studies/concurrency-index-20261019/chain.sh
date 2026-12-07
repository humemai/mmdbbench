#!/bin/bash
# REMOVE WHEN: the index-invariant findings are filed or dropped (or 2026-11-15).
# usage: chain.sh <N|R> kinds...   (seeds 1-30, 3 threads, 40 commits/thread, 8 keys)
v=$1; shift
for k in "$@"; do $(dirname $0)/run.sh $v $k 1 30 3 40 8; done
touch $(dirname $0)/out/$v.done
