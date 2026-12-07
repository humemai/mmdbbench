#!/bin/bash
# usage: rt.sh <venv-name> <test-tree> <jdk 21|25> <pytest args...>   runs from <tree>/test on cores 8-9
set -u
venv=$1; tree=$2; jdk=$3; shift 3
export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
ulimit -c 0
cd $tree/test
taskset -c 8-9 $BUILD_SCRATCH/jpype-signals/venv-$venv/bin/python -m pytest "$@" -p no:randomly -q --no-header
