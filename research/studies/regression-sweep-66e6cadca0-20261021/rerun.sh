#!/usr/bin/env bash
# rerun.sh OLD_SHA NEW_SHA [NEWDIR]: re-run this whole sweep for a new candidate as ONE background script (builds N's jars, clones and renames this directory, runs the correctness pass, the follow-ups and the A/B chain).
# Start it detached:  nohup nice -n 19 taskset -c 10-11 ./rerun.sh af98f36528 <26.10.2-candidate-sha-10> > rerun.log 2>&1 &
# Prerequisites: O's jars in ~/build-scratch/jars-<OLD>/arcadedb-lib (build with the same gh workflow if missing), O's outputs = the previous sweep's out/ (compare_sweep.py PREV is set below),
# docker images eclipse-temurin:25-jdk / :21-jdk and arcadedb-snap:cbf701d66e-ci. It never touches host mini. Typical wall time on this laptop: most of a day; the A/B part waits for cores 6-7, the memory gate and 65 C.
set -eu
OLD=$1; NEW=$2; SRC=$(cd "$(dirname "$0")" && pwd); PARENT=$(dirname "$SRC"); OLDDIR=$(basename "$SRC")
NEWDIR=${3:-regression-sweep-$NEW-$(date +%Y%m%d)}; D=$PARENT/$NEWDIR; H=$HOME/build-scratch
NEWFULL=$(gh api repos/ArcadeData/arcadedb/commits/$NEW --jq .sha)
mkdir -p "$D"; (cd "$SRC" && tar cf - --exclude=out --exclude=ab --exclude='out-extra' --exclude=__pycache__ --exclude='*.log' --exclude='*.done' --exclude=compare-raw.txt --exclude='SUMMARY*' --exclude='DRAFT*' .) | tar xf - -C "$D"
# the O side of this sweep (OLD_SHA in the copied files) becomes the previous sweep's N (OLDPREV); the previous N becomes the new N; the sweep directory is renamed first (its name holds OLDPREV)
sed -i "s#regression-sweep-$OLD-[0-9]*#$OLDDIR#" "$D/compare_sweep.py"   # PREV = this sweep's out/ (its N is the new O); done before the loop so the loop leaves compare_sweep.py alone
OLDPREV=$(echo "$OLDDIR" | sed -E 's/regression-sweep-([0-9a-f]+)-.*/\1/')
grep -rlE "$OLDPREV|$OLD" "$D" --include='*.sh' --include='*.py' --include='*.txt' --include='*.java' | grep -v '/compare_sweep.py$' | while read -r f; do
  sed -i -e "s#$OLDDIR#$NEWDIR#g" -e "s/$OLD/af98f36528/g" -e "s/$OLDPREV/$NEW/g" -e "s/af98f36528/$OLDPREV/g" "$f"; done
[ -n "${DRY:-}" ] && { echo "dry run: substitutions done in $D"; exit 0; }   # DRY=1: only copy and substitute, to inspect the copy
# N's jars and image
if [ ! -d "$H/jars-$NEW/arcadedb-lib" ]; then
  gh workflow run build-engine-jars.yml -R humemai/arcadedb-embedded-python -f ref=$NEWFULL -f exclude-ha-raft-shaded=true; sleep 20
  RID=$(gh run list -R humemai/arcadedb-embedded-python -w build-engine-jars.yml -L 1 --json databaseId --jq '.[0].databaseId'); gh run watch $RID -R humemai/arcadedb-embedded-python --exit-status > /dev/null
  mkdir -p "$H/jars-$NEW/arcadedb-lib"; gh run download $RID -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "$H/jars-$NEW/arcadedb-lib"
fi
CTX=$(mktemp -d "$H/ctx-XXXXXX"); cp "$D/Dockerfile.image" "$CTX/Dockerfile"; cp -r "$H/jars-$NEW/arcadedb-lib" "$CTX/lib"; docker build -q -t arcadedb-snap:sweep-$NEW-ci "$CTX" > /dev/null; rm -rf "$CTX"
cd "$D"; chmod +x ./*.sh runners/*/*.sh
export GATE_WAIT=7200
./run-full.sh > run-full.log 2>&1     # correctness pass, both JDKs (phase 1 small caps, phase 2 big caps)
./chain-g.sh > chain-g.log 2>&1       # targeted differentials (grouped neighbors, index vs scan, bucket insert race)
./chain-h.sh > chain-h.log 2>&1       # TsFresh9721 + TsUpgrade (needs O's jars for the write step)
./chain-i.sh > chain-i.log 2>&1       # JsonNested
./post2.sh > post2.log 2>&1           # follow-up reruns of items the main pass leaves open
[ -n "${SKIP_AB:-}" ] || ./ab-chain-n.sh > ab-chain-n.log 2>&1 # A/B timing, adaptive (SKIP_AB=1 stops after the correctness passes)
python3 make_summary.py > /dev/null   # writes SUMMARY.md (summary_head.py holds the narrative; edit it for the new sweep)
echo RERUN-DONE
