#!/usr/bin/env bash
# #10782 verification on the merge of PR #10834 (c3af6d9028, after) and its parent (b090cbebab, before, a control): CI jars for both (staggered so each
# jars.sh picks up its own run), then one MEASURE 1 line per library that exists, inserted just before rscale-100k-none (no after= gate: a gated line holds the lane).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028
declare -A FULL=([c3af6d9028]=$(gh api repos/ArcadeData/arcadedb/commits/c3af6d9028 --jq .sha) [b090cbebab]=$(gh api repos/ArcadeData/arcadedb/commits/b090cbebab --jq .sha))
for s in c3af6d9028 b090cbebab; do [ ${#FULL[$s]} -eq 40 ] || { echo "no full sha for $s"; exit 2; }; done
timeout 4500 bash "$W/jars.sh" c3af6d9028 "${FULL[c3af6d9028]}" > "$B/repros/verify-10782-20261028/jars-c3af6d9028.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$W/jars.sh" b090cbebab "${FULL[b090cbebab]}" > "$B/repros/verify-10782-20261028/jars-b090cbebab.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars c3af6d9028 rc=$r1, b090cbebab rc=$r2"
ok=()
for s in c3af6d9028 b090cbebab; do
  d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "${FULL[$s]}" "$d/BUILD-INFO.txt" 2>/dev/null; then ok+=("$s"); echo "$s: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"; else echo "$s: no library"; fi
done
[ ${#ok[@]} -eq 2 ] || { echo "need both libraries for a before/after; nothing queued"; exit 1; }
cd "$B" && python3 -I - <<'EOF'
import os
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
m = [i for i, l in enumerate(L) if l.startswith('rscale-100k-none |')]; assert len(m) == 1, m; i = m[0]
R = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10782-20261028/run.sh'
new = ['# P2, 2026-10-28: #10782 verification (PR #10834 merged as c3af6d9028): before = parent b090cbebab (control, expected to come up short), after = c3af6d9028; N=300k SIFT, 20 matching rows, JDK 21 and 25. MEASURE 1. Untimed',
       f'verify-10782-before-b090cbebab | 1 | 4 | 5 | 4,5 | bash {R} $BUILD_SCRATCH/jars-b090cbebab/arcadedb-lib before-b090cbebab "21 25" 300000 20 50 control',
       f'verify-10782-after-c3af6d9028 | 1 | 4 | 5 | 4,5 | bash {R} $BUILD_SCRATCH/jars-c3af6d9028/arcadedb-lib after-c3af6d9028 "21 25" 300000 20 50']
assert not any(l.startswith('verify-10782-before') or l.startswith('verify-10782-after') for l in L)
L[i:i] = new
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('inserted 2 line(s) before rscale-100k-none')
EOF
