#!/usr/bin/env bash
# src.sh PATH [FROM [TO]] [SHA]: print lines of an upstream file at a commit (default cecb369df9f1ec0068a9143bef546a3d6f3e92ad), with line numbers
P=$1; A=${2:-1}; B=${3:-100000}; SHA=${SHA:-cecb369df9f1ec0068a9143bef546a3d6f3e92ad}
git -C $REPOS/humemai/arcadedb-embedded-python show "${SHA}:${P}" | awk -v a=$A -v b=$B 'NR>=a && NR<=b {printf "%d\t%s\n", NR, $0}'
