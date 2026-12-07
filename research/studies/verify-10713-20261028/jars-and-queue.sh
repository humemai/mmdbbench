#!/usr/bin/env bash
# #10713 verification on the merge of PR #10844 (cfd380fae6, after) and its parent (1501a6ff13, before, a control): CI jars for both (staggered so each jars.sh picks up its own run),
# then two MEASURE 1 lines inserted just before the comment block above soak-clean (no after= gate: a gated line holds the lane).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028; V=$B/repros/verify-10713-20261028
declare -A FULL=([cfd380fae6]=$(gh api repos/ArcadeData/arcadedb/commits/cfd380fae6 --jq .sha) [1501a6ff13]=$(gh api repos/ArcadeData/arcadedb/commits/1501a6ff13 --jq .sha))
for s in cfd380fae6 1501a6ff13; do [ ${#FULL[$s]} -eq 40 ] || { echo "no full sha for $s"; exit 2; }; done
timeout 4500 bash "$W/jars.sh" cfd380fae6 "${FULL[cfd380fae6]}" > "$V/jars-cfd380fae6.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$W/jars.sh" 1501a6ff13 "${FULL[1501a6ff13]}" > "$V/jars-1501a6ff13.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars cfd380fae6 rc=$r1, 1501a6ff13 rc=$r2"
ok=()
for s in cfd380fae6 1501a6ff13; do
  d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "${FULL[$s]}" "$d/BUILD-INFO.txt" 2>/dev/null; then ok+=("$s"); echo "$s: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"; else echo "$s: no library"; fi
done
[ ${#ok[@]} -eq 2 ] || { echo "need both libraries for a before/after; nothing queued"; exit 1; }
cd "$B" && uv run --no-project python - <<'PYEOF'
import os
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
m = [i for i, l in enumerate(L) if l.startswith('soak-clean |')]; assert len(m) == 1, m; i = m[0]
while L[i - 1].startswith('#'): i -= 1
R = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10713-20261028/run.sh'
new = ['# P2, 2026-10-28: #10713 verification (PR #10844 merged as cfd380fae6): fused PQ codes read by the PQ walk (SQL vector.neighbors, Java findNeighbors), PRODUCT 16x256 fusedPQ true vs false, SIFT 100k; before = parent 1501a6ff13 (control, no fusedPQWalks counter), after = cfd380fae6; JDK 21 and 25. MEASURE 1. Untimed',
       f'verify-10713-before-1501a6ff13 | 1 | 4 | 5 | 4,5 | bash {R} $BUILD_SCRATCH/jars-1501a6ff13/arcadedb-lib before-1501a6ff13 control',
       f'verify-10713-after-cfd380fae6 | 1 | 4 | 5 | 4,5 | bash {R} $BUILD_SCRATCH/jars-cfd380fae6/arcadedb-lib after-cfd380fae6']
n0 = len(L)
assert not any(l.startswith('verify-10713-') for l in L)
L[i:i] = new
assert len(L) == n0 + 3
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('inserted 2 line(s) before the soak-clean comment block')
PYEOF
