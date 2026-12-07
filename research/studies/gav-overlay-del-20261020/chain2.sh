#!/usr/bin/env bash
# REMOVE WHEN: see GavOverlayDel.java. After chain.sh: the head with the dense translation cache (d576456843), both modes, twice for SYNC.
H=$(cd "$(dirname "$0")" && pwd); RUN=39377772321; S=d576456843; J=~/build-scratch/jars-$S
until grep -q "CHAIN-DONE\|BUILD FAILED" "$H/chain.log" 2>/dev/null; do sleep 20; done
gh run watch "$RUN" -R humemai/arcadedb-embedded-python --exit-status > /dev/null 2>&1 || { echo "BUILD FAILED $RUN"; exit 1; }
if [ ! -d "$J/arcadedb-lib" ]; then
  T=$(mktemp -d ~/build-scratch/dl-XXXX); gh run download "$RUN" -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "$T" || exit 1
  mkdir -p "$J/arcadedb-lib"; mv "$T"/BUILD-INFO.txt "$J/" 2>/dev/null; mv "$T"/* "$J/arcadedb-lib/"; rmdir "$T"
fi
grep -i "ref\|sha" "$J/BUILD-INFO.txt" | head -3
"$H/run.sh" $S SYNCHRONOUS; "$H/run.sh" $S ASYNCHRONOUS; "$H/run.sh" $S SYNCHRONOUS
echo CHAIN2-DONE
