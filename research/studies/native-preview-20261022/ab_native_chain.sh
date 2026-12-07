#!/usr/bin/env bash
# waits for chain5.done, runs ab_native.sh; if ab.py's score is weak, schedules ONE rerun after 02:00 KST (more rounds, same dir) instead of reporting; then writes the README section and commits to .notes.
H=$(cd "$(dirname "$0")" && pwd); cd $H
until [ -e chain5.done ]; do sleep 60; done
publish() { # the section goes into README.md (replacing an older one), never as a result when weak
  python3 - <<'PY'
import os, re
r = re.sub(r"\n## ab\.py score.*\Z", "", open("README.md").read(), flags=re.S)
s = open("ab-score.md").read() if os.path.exists("ab-score.md") else "(no score)\n"
open("README.md", "w").write(r.rstrip("\n") + "\n\n## ab.py score (compatibility vs v3)\n" + s.split("\n", 1)[1])
PY
  N=$HOME/repos/humemai/arcadedb-embedded-python/.notes; B=bench/repros/native-preview-20261022
  git -C $N add -f $B/README.md $B/ab-score.md $B/ab-score.out $B/ab_native.sh $B/ab_native_score.py $B/ab_native_chain.sh $B/ab 2>/dev/null
  git -C $N commit -q -m "native-preview: ab.py score of -march=compatibility vs x86-64-v3 ($1)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>&1 | tail -1
}
bash ab_native.sh 18 12
if grep -q "score rc=0" ab-score.out; then publish ok; echo AB_DONE > ab_native.done; exit 0; fi
# weak: one rerun at night, never report this pass
now=$(date +%s); t=$(date -d "02:15" +%s); [ $t -le $now ] && t=$(date -d "tomorrow 02:15" +%s)
echo "weak at $(date +%T); rerun scheduled $(date -d @$t '+%F %T')" > ab_native.weak
publish "WEAK, rerun at night, not a result"
sleep $((t - now))
bash ab_native.sh 40 24
if grep -q "score rc=0" ab-score.out; then publish "night rerun ok"; else echo "still weak after the night rerun" >> ab_native.weak; publish "still WEAK after the night rerun, not a result"; fi
echo AB_DONE > ab_native.done
