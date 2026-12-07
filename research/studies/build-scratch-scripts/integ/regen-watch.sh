#!/usr/bin/env bash
# waits for 'mini-ab FINAL ALL-DONE' in mini's STATUS.txt, regenerates the subset drafts from current origin/main, commits them in .notes
O=$BUILD_SCRATCH/integ; N=$REPOS/humemai/arcadedb-embedded-python/.notes
until ssh -o ConnectTimeout=10 mini 'grep -q "mini-ab FINAL ALL-DONE" ~/STATUS.txt'; do sleep 120; done
echo "marker seen $(date +%T)" > $O/regen.out
bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/tools/regen-drafts.sh >> $O/regen.out 2>&1
if grep -q "check rc=0" $O/regen.out; then
  D=bench/stages-draft/2611s-20261022
  git -C $N add $D/qS*.sh && git -C $N commit -q -m "Subset drafts regenerated from final main $(grep -o 'origin/main [0-9a-f]*' $O/regen.out | tail -1) (marker mini-ab FINAL ALL-DONE, check rc 0)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" -- $D && echo "committed $(git -C $N log --oneline -1)" >> $O/regen.out
else echo "CHECK FAILED" >> $O/regen.out; fi
echo REGEN-DONE >> $O/regen.out
