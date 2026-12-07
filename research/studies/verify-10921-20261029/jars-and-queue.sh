#!/usr/bin/env bash
# REMOVE WHEN: #10921 is verified on its merge commit. Review evidence for PR ArcadeData/arcadedb#10957 (lvca, fixes our #10921): reads the PR head NOW, writes PINS for it,
# fetches its CI jars, then queues the #10685/#10921 selectivity sweep (verify-10685-20261028/run.sh, 100k SIFT, M = 20/200/2000/20000, JDK 21 and 25) on them, one
# MEASURE 1 line per M named by the head (sel10921-<sha10>-m<M>), before the native-e353330c5c block (light lines: the 03:00 heavy gate does not hold them); lines of an
# older head are removed. Before = the same sweep on the PR's merge-base e353330c5c (sel-e353330c5c-m*, 2026-10-29 17:0x). Rerun this when the PR head moves (STALE event).
set -eu
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; W=$B/repros/verify-wave-20261028; H=$B/repros/verify-10921-20261029
# settle (2026-10-29 23:3x: the head moved twice within 20 min of fetching jars): wait until the head is unchanged for SETTLE s (default 1800), up to 6 h; a PR that
# is no longer open stops this script (merged: verify on the merge commit with its parent as the before, a different job).
last=""; since=$(date +%s); end=$(( $(date +%s) + 21600 ))
while :; do st=$(gh pr view 10957 -R ArcadeData/arcadedb --json state,headRefOid --jq '"\(.state) \(.headRefOid)"') || { sleep 60; continue; }
  [ "${st%% *}" = OPEN ] || { echo "$(date +%T) PR is ${st%% *}: not measuring the PR head; verify the merge commit instead"; exit 3; }
  h=${st#* }; [ "$h" = "$last" ] || { last=$h; since=$(date +%s); echo "$(date +%T) head ${h:0:10}, waiting ${SETTLE:-1800} s for it to settle"; }
  [ $(( $(date +%s) - since )) -ge "${SETTLE:-1800}" ] && break
  [ "$(date +%s)" -ge "$end" ] && { echo "$(date +%T) the PR head kept moving for 6 h; not measuring"; exit 4; }
  sleep 300; done
FULL=$last; S=${FULL:0:10}; [ ${#FULL} -eq 40 ] || { echo "no PR head"; exit 2; }
MB=$(gh api "repos/ArcadeData/arcadedb/compare/main...$FULL" --jq .merge_base_commit.sha); [ "${MB:0:10}" = e353330c5c ] || echo "NOTE: merge-base is now ${MB:0:10}, not e353330c5c: the before sweep no longer matches"
printf 'pr ArcadeData/arcadedb#10957 open %s\npath %s/build-scratch/jars-%s/arcadedb-lib\nchecked %s\n' "$FULL" "$HOME" "$S" "$(date +%F)" > "$H/PINS"
timeout 4500 bash "$W/jars.sh" "$S" "$FULL" > "$H/jars-$S.out" 2>&1 || { echo "jars.sh failed for $S"; exit 1; }
d=$HOME/build-scratch/jars-$S; grep -q "$FULL" "$d/BUILD-INFO.txt" || { echo "library $d is not $FULL"; exit 1; }
echo "$S: $(grep -m1 '^commit' "$d/BUILD-INFO.txt")"
cd "$B" && uv run --no-project python - "$S" <<'PYEOF'
import os, sys
s = sys.argv[1]
p = 'MEASURE-QUEUE.txt'; L = open(p).read().split('\n')
L = [l for l in L if not l.startswith('sel10921-') and not l.startswith('# P1, 2026-10-29: review evidence for PR #10957')]
import glob
for f in glob.glob(os.path.expanduser('~/build-scratch/measure-queue/sel10921-*')):
    if not os.path.basename(f).startswith(f'sel10921-{s}-'): os.remove(f)   # markers and logs of an older head
m = [i for i, l in enumerate(L) if l.startswith('native-e353330c5c-image |')]; assert len(m) == 1, m; i = m[0]
while L[i - 1].startswith('#'): i -= 1
A = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10685-20261028/run.sh'
P = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10921-20261029/PINS'
new = [f'# P1, 2026-10-29: review evidence for PR #10957 (fixes our #10921): the selectivity sweep on the PR head {s} (before = sel-e353330c5c-m*, the merge-base), JDK 21 and 25.']
new += [f'sel10921-{s}-m{m} | 1 | 4 | 5 | 4,5 | bash {A} $BUILD_SCRATCH/jars-{s}/arcadedb-lib sel-{s}-m{m} "21 25" 100000 {m} 50 | pins={P}' for m in (20, 200, 2000, 20000)]
L[i:i] = new
open(p + '.new', 'w').write('\n'.join(L)); os.replace(p + '.new', p)
print('queued', len(new) - 1, 'line(s) for', s)
PYEOF
