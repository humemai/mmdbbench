#!/usr/bin/env bash
# #10709 and #10746 verification on the merge of PR #10836 (6ed5af5354, after) and its parent (355b266464, before, a control): CI jars for both (staggered so each
# jars.sh picks up its own run), then 4 MEASURE 1 lines (one before and one after per issue) inserted just before rscale-100k-none (no after= gate: a gated line holds the lane).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028; V=$B/repros/verify-wave2-20261028
declare -A FULL=([6ed5af5354]=6ed5af53541115a3aadf77d9b839754d8f0d4f25 [355b266464]=355b266464caaf78f4b1178b54fb6b97521f17c6)
for s in 6ed5af5354 355b266464; do [ ${#FULL[$s]} -eq 40 ] || { echo "no full sha for $s"; exit 2; }; done
timeout 4500 bash "$W/jars.sh" 6ed5af5354 "${FULL[6ed5af5354]}" > "$V/jars-6ed5af5354.out" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$W/jars.sh" 355b266464 "${FULL[355b266464]}" > "$V/jars-355b266464.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars 6ed5af5354 rc=$r1, 355b266464 rc=$r2"
ok=()
for s in 6ed5af5354 355b266464; do
  d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "${FULL[$s]}" "$d/BUILD-INFO.txt" 2>/dev/null; then ok+=("$s"); echo "$s: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"; else echo "$s: no library"; fi
done
[ ${#ok[@]} -eq 2 ] || { echo "need both libraries for a before/after; nothing queued"; exit 1; }
cd "$B" && python3 -I - <<'PYEOF'
import os
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
m = [i for i, l in enumerate(L) if l.startswith('rscale-100k-none |')]; assert len(m) == 1, m; i = m[0]
R = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-wave2-20261028/arm.sh'
J = '$BUILD_SCRATCH/jars-%s/arcadedb-lib'
new = ['# P2, 2026-10-28: #10709 and #10746 verification (PR #10836 merged as 6ed5af5354): before = parent 355b266464 (control, expected to FAIL), after = 6ed5af5354; JDK 21 and 25, cores 4,5, -m 3g. MEASURE 1. Untimed (page counts)']
names = []
for issue in ('10709', '10746'):
    names.append(f'verify-wave2-{issue}-before-355b266464 | 1 | 3 | 4 | 4,5 | bash {R} {issue} {J % "355b266464"} before-355b266464 control')
    names.append(f'verify-wave2-{issue}-after-6ed5af5354 | 1 | 3 | 4 | 4,5 | bash {R} {issue} {J % "6ed5af5354"} after-6ed5af5354')
new += names
for n in names:
    nm = n.split(' | ')[0]
    assert not any(l.startswith(nm + ' |') for l in L), nm
assert not any('|' in c for n in names for c in [n.split(' | ', 5)[5]])
L[i:i] = new
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('inserted %d line(s) before rscale-100k-none' % len(new))
PYEOF
