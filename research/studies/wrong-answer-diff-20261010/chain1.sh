#!/usr/bin/env bash
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
cd "$(dirname "$0")"
TAG=s2061-2260 ./run.sh main 25 GraphDiff3 2061 2260
TAG=s2001-2060 ./run.sh prev 25 GraphDiff3 2001 2060
TAG=s2001-2060 ./run.sh main 21 GraphDiff3 2001 2060
TAG=s101-300 ./run.sh main 25 GraphLaneDiff 200 4
TAG=s101-300 ./run.sh prev 25 GraphLaneDiff 200 4
TAG=s101-300 ./run.sh main 21 GraphLaneDiff 100 4
TAG=s100 ./run.sh main 25 LsqbDiff 100 4
TAG=s100 ./run.sh prev 25 LsqbDiff 100 4
echo CHAIN1 DONE
