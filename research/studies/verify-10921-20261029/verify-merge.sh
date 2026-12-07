#!/usr/bin/env bash
# REMOVE WHEN: #10921 is verified and posted. #10921 verification on the merge of PR #10957 (9b171025bb, after) and its parent (f107a15d8e, before): CI jars for both
# (staggered so each jars.sh finds its own run), then the selectivity sweep (verify-10685-20261028/run.sh, 100k SIFT, M = 20/200/2000/20000, JDK 21 and 25) on each,
# one MEASURE 1 line per commit and M, before the native-e353330c5c block (light lines: the 03:00 heavy gate does not hold them). Lines of the PR-head job are removed.
set -eu
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028; H=$B/repros/verify-10921-20261029
MC=9b171025bbc61caf30fb9000048d126ec95b5e84; P1=f107a15d8e1b5ac8aa562795046108379cb7f4b0
timeout 4500 bash "$W/jars.sh" "${MC:0:10}" "$MC" > "$H/jars-${MC:0:10}.out" 2>&1 & a=$!
sleep 150
timeout 4500 bash "$W/jars.sh" "${P1:0:10}" "$P1" > "$H/jars-${P1:0:10}.out" 2>&1 & b=$!
wait $a; ra=$?; wait $b; rb=$?; echo "jars ${MC:0:10} rc=$ra, ${P1:0:10} rc=$rb"
for s in $MC $P1; do grep -q "$s" "$HOME/build-scratch/jars-${s:0:10}/BUILD-INFO.txt" || { echo "no library for ${s:0:10}; nothing queued"; exit 1; }; done
cd "$B" && uv run --no-project python - "${MC:0:10}" "${P1:0:10}" <<'PYEOF'
import glob, os, sys
mc, p1 = sys.argv[1], sys.argv[2]
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
L = [l for l in L if not l.startswith('sel10921-') and not l.startswith('# P1, 2026-10-29: review evidence for PR #10957')]
for f in glob.glob(os.path.expanduser('~/build-scratch/measure-queue/sel10921-*')): os.remove(f)
m = [i for i, l in enumerate(L) if l.startswith('native-e353330c5c-image |')]; assert len(m) == 1, m; i = m[0]
while L[i - 1].startswith('#'): i -= 1
A = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10685-20261028/run.sh'
P = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10921-20261029/PINS.merge'
new = [f'# P1, 2026-10-29: #10921 verification: PR #10957 merged as {mc}; the selectivity sweep on the merge and its parent {p1}, JDK 21 and 25.']
for tag, s in (('parent', p1), ('merge', mc)):
    new += [f'sel10921-{tag}-{s}-m{m} | 1 | 4 | 5 | 4,5 | bash {A} $BUILD_SCRATCH/jars-{s}/arcadedb-lib sel-{s}-m{m} "21 25" 100000 {m} 50 | pins={P}' for m in (20, 200, 2000, 20000)]
L[i:i] = new
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('queued', len(new) - 1, 'line(s)')
PYEOF
