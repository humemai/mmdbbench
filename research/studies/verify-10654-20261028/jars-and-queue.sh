#!/usr/bin/env bash
# #10654 verification on the merge of PR #10821 (886634a534, after) and its parent (ff58245c78, before): CI jars for both (the second started 150 s after the first so each jars.sh picks up its own run),
# then 12 MEASURE 1 lines (r1..r6, each a before and an after, alternating) inserted just before soak-clean and its comment. Six fresh JVMs per library per JDK: the allocation figure can be bimodal across launches.
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; D=$B/repros/verify-10654-20261028; W=$B/repros/verify-wave-20261028
AFTER=886634a534; BEFORE=ff58245c78
FA=$(gh api repos/ArcadeData/arcadedb/commits/$AFTER --jq .sha); FB=$(gh api repos/ArcadeData/arcadedb/commits/$BEFORE --jq .sha)
[ ${#FA} -eq 40 ] && [ ${#FB} -eq 40 ] || { echo "no full sha: after=$FA before=$FB"; exit 2; }
[ "$(gh api repos/ArcadeData/arcadedb/commits/$AFTER --jq '.parents[0].sha')" = "$FB" ] || { echo "$BEFORE is not the first parent of $AFTER"; exit 2; }
echo "after=$FA before=$FB"
fresh=1; [ -d "$HOME/build-scratch/jars-$AFTER/arcadedb-lib" ] && fresh=0
timeout 4500 bash "$W/jars.sh" $AFTER "$FA" > "$D/jars-$AFTER.out" 2>&1 & p1=$!
[ $fresh = 1 ] && sleep 150
timeout 4500 bash "$W/jars.sh" $BEFORE "$FB" > "$D/jars-$BEFORE.out" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars $AFTER rc=$r1, $BEFORE rc=$r2"
ok=0
for pair in "$AFTER:$FA" "$BEFORE:$FB"; do
  s=${pair%%:*}; f=${pair##*:}; d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "$f" "$d/BUILD-INFO.txt" 2>/dev/null; then ok=$((ok + 1)); echo "$s: $(head -n 1 "$d/BUILD-INFO.txt")"; else echo "$s: no library naming $f"; fi
done
[ $ok -eq 2 ] || { echo "need both libraries for a before/after; nothing queued"; exit 1; }
cd "$B" && AFTER=$AFTER BEFORE=$BEFORE RUN=$D/run.sh uv run --no-project python - <<'PYEOF'
import os
A, Bf, RUN = os.environ['AFTER'], os.environ['BEFORE'], os.environ['RUN']
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
m = [i for i, l in enumerate(L) if l.startswith('soak-clean |')]; assert len(m) == 1, m; i = m[0]
while L[i - 1].startswith('#'): i -= 1
lib = lambda s: f'$BUILD_SCRATCH/jars-{s}/arcadedb-lib'
new = ['# P2, 2026-10-28: #10654 verification (PR #10821 merged as 886634a534, parent ff58245c78): Alloc10654, 2,000,000 rows into a type with one UNIQUE index, B per inserted row and per index lookup, JDK 21 and 25. '
       'Six fresh JVMs per library per JDK (r1..r6, alternating before/after): the figure can be bimodal across launches, so the report is the distribution. MEASURE 1, about 5 minutes each (two JDKs). Untimed (bytes)']
names = []
for r in range(1, 7):
    for side, s in (('before', Bf), ('after', A)):
        n = f'verify-10654-r{r}-{side}-{s}'; names.append(n)
        new.append(f'{n} | 1 | 6 | 6 | 4,5 | bash {RUN} {lib(s)} r{r}-{side}-{s}')
assert len(names) == 12 and len(set(names)) == 12
assert not any(l.startswith('verify-10654-') for l in L), 'names already present'
before_n = len(L)
L[i:i] = new
assert len(L) == before_n + 13
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print(f'inserted {len(new)} line(s) (1 comment + 12 jobs) before soak-clean at line {i + 1}')
PYEOF
