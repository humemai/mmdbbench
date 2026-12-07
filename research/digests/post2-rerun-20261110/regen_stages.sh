#!/usr/bin/env bash
# Regenerate the 44 post2 stages for the harness head, copy post2.pins with the new HARNESS_SHA, bash -n every file.
set -eu
SP=/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad
OUT=$SP/gen_post2_livepin2
NEW=$(git -C $BUILD_SCRATCH/post2-rerun-wt rev-parse HEAD)
OLD=66d0a21778f6604f2011d722522f33755b333666
[[ $NEW =~ ^[0-9a-f]{40}$ ]]
bash $BUILD_SCRATCH/post2-smoke-20261110/fix/gen.sh "$OUT" "$NEW"
n=0; bad=0
while IFS= read -r f; do n=$((n+1)); bash -n "$f" || { echo "BASH -N FAIL $f"; bad=$((bad+1)); }; done < <(find "$OUT" -type f -name '*.sh' | sort)
echo "bash -n: $n file(s), $bad failure(s)"
echo "ORDER.txt lines: $(wc -l < "$OUT/ORDER.txt")"
echo "stage scripts: jvm $(ls "$OUT/jvm" | wc -l) native $(ls "$OUT/native" | wc -l)"
echo "files naming the new sha: $(grep -rl "$NEW" "$OUT" | wc -l); files still naming the old sha: $(grep -rl "$OLD" "$OUT" | wc -l)"
# post2.pins2: only HARNESS_SHA changes
sed "s/^HARNESS_SHA=.*/HARNESS_SHA=$NEW/" "$SP/post2.pins" > "$SP/post2.pins2"
grep -c "^HARNESS_SHA=$NEW$" "$SP/post2.pins2"
diff "$SP/post2.pins" "$SP/post2.pins2" | cut -c1-120 || true
# what differs from the previous generation besides the sha
diff -r "$SP/gen_post2_livepin" "$OUT" | grep -v "$OLD\|$NEW" | grep '^[<>]' | head -5 || true
echo "regen done for $NEW"
