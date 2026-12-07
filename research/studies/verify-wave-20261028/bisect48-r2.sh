#!/usr/bin/env bash
# Round 2 of the JDK 25 +48 B/row bisect: CI jars for 2a205e8b5a and fe0a2f4aa0 (staggered so each jars.sh picks up its own run),
# then insert one MEASURE 1 line per library that exists, just before rscale-100k-none (no after= gate: a gated line would hold the lane).
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028
cd $REPOS/humemai/arcadedb-embedded-python || exit 2
declare -A FULL; for s in 2a205e8b5a fe0a2f4aa0; do FULL[$s]=$(git rev-parse "$s") || exit 2; done
timeout 4500 bash "$W/jars.sh" 2a205e8b5a "${FULL[2a205e8b5a]}" > "$W/jars-2a205e8b5a.log" 2>&1 & p1=$!
sleep 150
timeout 4500 bash "$W/jars.sh" fe0a2f4aa0 "${FULL[fe0a2f4aa0]}" > "$W/jars-fe0a2f4aa0.log" 2>&1 & p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "jars 2a205e8b5a rc=$r1, fe0a2f4aa0 rc=$r2"
ok=()
for s in 2a205e8b5a fe0a2f4aa0; do
  d=$HOME/build-scratch/jars-$s
  if [ -d "$d/arcadedb-lib" ] && grep -q "${FULL[$s]}" "$d/BUILD-INFO.txt" 2>/dev/null; then ok+=("$s"); echo "$s: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"; else echo "$s: no library"; fi
done
[ ${#ok[@]} -gt 0 ] || exit 1
cd "$B" && python3 -I - "${ok[@]}" <<'EOF'
import os, sys
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
m = [i for i, l in enumerate(L) if l.startswith('rscale-100k-none |')]; assert len(m) == 1, m; i = m[0]
A = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-wave-20261028/arm.sh'
new = [f'bisect48-{s} | 1 | 3 | 4 | 4,5 | bash {A} 10655 $BUILD_SCRATCH/jars-{s}/arcadedb-lib bisect-{s} control' for s in sys.argv[1:]]
assert not any(l.split(' |')[0] in [n.split(' |')[0] for n in new] for l in L)
L[i:i] = new
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('inserted', len(new), 'line(s) before rscale-100k-none')
EOF
