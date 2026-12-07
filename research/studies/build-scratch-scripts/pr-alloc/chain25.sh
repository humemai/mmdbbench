#!/usr/bin/env bash
# wait for the JDK 21 run, then JDK 25 (same worktrees, so not in parallel)
until [ -e $HOME/build-scratch/pr-alloc/test-done-jdk21 ]; do sleep 20; done
exec $HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/pr-alloc/t.sh 25
