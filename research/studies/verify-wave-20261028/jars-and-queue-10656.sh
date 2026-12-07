#!/usr/bin/env bash
# #10656 verification on the merge of PR #10852 (4be4334c89, after) and its parent (ffae0efbf9, before, a control): CI jars for both (staggered so each
# jars.sh picks up its own run), then one MEASURE 1 line per library that exists, inserted just before soak-clean and its comment (no after= gate: a gated line holds the lane).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028
declare -A FULL=([4be4334c89]=$(gh api repos/ArcadeData/arcadedb/commits/4be4334c89 --jq .sha) [ffae0efbf9]=$(gh api repos/ArcadeData/arcadedb/commits/ffae0efbf9 --jq .sha))
for s in 4be4334c89 ffae0efbf9; do [ ${#FULL[$s]} -eq 40 ] || { echo "no full sha for $s"; exit 2; }; done
timeout 4500 bash "$W/jars.sh" 4be4334c89 "${FULL[4be4334c89]}" > "$B/repros/verify-wave-20261028/jars-4be4334c89.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$W/jars.sh" ffae0efbf9 "${FULL[ffae0efbf9]}" > "$B/repros/verify-wave-20261028/jars-ffae0efbf9.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars 4be4334c89 rc=$r1, ffae0efbf9 rc=$r2"
ok=()
for s in 4be4334c89 ffae0efbf9; do
  d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "${FULL[$s]}" "$d/BUILD-INFO.txt" 2>/dev/null; then ok+=("$s"); echo "$s: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"; else echo "$s: no library"; fi
done
[ ${#ok[@]} -eq 2 ] || { echo "need both libraries for a before/after; nothing queued"; exit 1; }
cd "$B" && uv run --no-project python - <<'PYEOF'
import os
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
m = [i for i, l in enumerate(L) if l.startswith('soak-clean |')]; assert len(m) == 1, m; i = m[0]
while L[i - 1].startswith('#'): i -= 1
A = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-wave-20261028/arm.sh'
new = ['# P2, 2026-10-28: #10656 verification (PR #10852 merged as 4be4334c89): Alloc10655 B per scanned row, parent ffae0efbf9 (control) vs merge, JDK 21 and 25. MEASURE 1, under a minute each. Untimed (bytes)',
       f'verify-10656-before-ffae0efbf9 | 1 | 3 | 4 | 4,5 | bash {A} 10655 $BUILD_SCRATCH/jars-ffae0efbf9/arcadedb-lib before10656-ffae0efbf9 control',
       f'verify-10656-after-4be4334c89 | 1 | 3 | 4 | 4,5 | bash {A} 10655 $BUILD_SCRATCH/jars-4be4334c89/arcadedb-lib after10656-4be4334c89 control']
assert not any(l.startswith('verify-10656-') for l in L)
L[i:i] = new
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('inserted 2 line(s) before soak-clean')
PYEOF
