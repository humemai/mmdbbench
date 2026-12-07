#!/usr/bin/env bash
# REMOVE WHEN: see GavOverlayDel.java. Waits for the #10432 head jar build, unpacks it, runs head and main once more each.
H=$(cd "$(dirname "$0")" && pwd); RUN=$(cat ~/build-scratch/pr-10432.id); S=63c58767c2; J=~/build-scratch/jars-$S
gh run watch "$RUN" -R humemai/arcadedb-embedded-python --exit-status > /dev/null 2>&1 || { echo "BUILD FAILED $RUN"; exit 1; }
if [ ! -d "$J/arcadedb-lib" ]; then
  T=$(mktemp -d ~/build-scratch/dl-XXXX); gh run download "$RUN" -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "$T" || exit 1
  mkdir -p "$J/arcadedb-lib"; mv "$T"/BUILD-INFO.txt "$J/" 2>/dev/null; mv "$T"/* "$J/arcadedb-lib/"; rmdir "$T"
fi
grep -i "ref\|sha" "$J/BUILD-INFO.txt" | head -3
"$H/run.sh" $S SYNCHRONOUS; "$H/run.sh" $S ASYNCHRONOUS; "$H/run.sh" 58e00054b1 ASYNCHRONOUS; "$H/run.sh" $S SYNCHRONOUS
echo CHAIN-DONE
