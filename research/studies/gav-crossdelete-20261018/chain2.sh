#!/usr/bin/env bash
# REMOVE WHEN: the cross-thread edge-delete findings are filed or dropped. Sequential on cores 8-11.
cd "$(dirname "$0")"
./run.sh e5040d0339 25 none 1 40
./run.sh e5040d0339 21 none 1 40
./run.sh cdaade99c1 21 none 1 40
./run.sh cdaade99c1 25 SYNCHRONOUS 1 30
./run.sh cdaade99c1 25 ASYNCHRONOUS 1 30
echo CHAIN2-DONE
