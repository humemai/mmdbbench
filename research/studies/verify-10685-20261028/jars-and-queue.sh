#!/usr/bin/env bash
# #10685 verification on the merge of PR #10808 (81c30122fc, after) and its parent (330d713515, before, a control): CI jars for both (staggered so each
# jars.sh picks up its own run), then one MEASURE 1 line per library that exists, inserted just before soak-clean and its comment (no after= gate: a gated line holds the lane).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028
declare -A FULL=([81c30122fc]=$(gh api repos/ArcadeData/arcadedb/commits/81c30122fc --jq .sha) [330d713515]=$(gh api repos/ArcadeData/arcadedb/commits/330d713515 --jq .sha))
for s in 81c30122fc 330d713515; do [ ${#FULL[$s]} -eq 40 ] || { echo "no full sha for $s"; exit 2; }; done
timeout 4500 bash "$W/jars.sh" 81c30122fc "${FULL[81c30122fc]}" > "$B/repros/verify-10685-20261028/jars-81c30122fc.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$W/jars.sh" 330d713515 "${FULL[330d713515]}" > "$B/repros/verify-10685-20261028/jars-330d713515.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars 81c30122fc rc=$r1, 330d713515 rc=$r2"
ok=()
for s in 81c30122fc 330d713515; do
  d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "${FULL[$s]}" "$d/BUILD-INFO.txt" 2>/dev/null; then ok+=("$s"); echo "$s: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"; else echo "$s: no library"; fi
done
[ ${#ok[@]} -eq 2 ] || { echo "need both libraries for a before/after; nothing queued"; exit 1; }
cd "$B" && uv run --no-project python - <<'PYEOF'
import os
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
m = [i for i, l in enumerate(L) if l.startswith('soak-clean |')]; assert len(m) == 1, m; i = m[0]
while L[i - 1].startswith('#'): i -= 1
A = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10685-20261028/run.sh'
new = ['# P2, 2026-10-28: #10685 verification (PR #10808 merged as 81c30122fc): queryNodes pre-filter (fourth argument) on 100k SIFT with 20 matching rows, parent 330d713515 (control: the four-argument form is an error there) vs merge, JDK 21 and 25. MEASURE 1, a few minutes each. Untimed',
       f'verify-10685-before-330d713515 | 1 | 4 | 5 | 4,5 | bash {A} $BUILD_SCRATCH/jars-330d713515/arcadedb-lib before-330d713515 "21 25" 100000 20 50 control',
       f'verify-10685-after-81c30122fc | 1 | 4 | 5 | 4,5 | bash {A} $BUILD_SCRATCH/jars-81c30122fc/arcadedb-lib after-81c30122fc "21 25" 100000 20 50']
assert not any(l.startswith('verify-10685-') for l in L)
L[i:i] = new
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('inserted 2 line(s) before soak-clean')
PYEOF
