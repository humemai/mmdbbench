#!/usr/bin/env bash
# release_pr10975.sh: remove the skip marker of the PR #10975 timed queue line (OUT=pr10975-dbpedia-100k) once, for the merge sha10 in pr10975.merge-sha (written by pr10975_cell.sh), the untimed prep
# (pr10975-prep-<sha10>-<cell>.OK) AND the dry run (pr10975-dry-<sha10>.OK) ended OK. Called by pr10975_cell.sh and dry_pr10975.sh. Pattern of release_main.sh. Never removes anything else.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip; CELL=dbpedia-openai3-1536-100000; M=$SK/vector-quant-screen-20261025_java-layer@pr10975-dbpedia-100k
[ -s "$H/pr10975.merge-sha" ] || { echo "release_pr10975: no merge sha state file, nothing released"; exit 0; }
S=$(awk 'NR==1{print $1}' "$H/pr10975.merge-sha")
if [ -e "$H/pr10975-prep-$S-$CELL.OK" ] && [ -e "$H/pr10975-dry-$S.OK" ]; then [ -e "$M" ] && rm -f "$M" && echo "$(date -Is) released queue line pr10975-dbpedia-100k (merge $S)"; fi
exit 0
