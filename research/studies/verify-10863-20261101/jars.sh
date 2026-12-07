#!/usr/bin/env bash
# jars.sh: engine jars (arcadedb-lib) of the three commits in shas.sh, from CI (workflow build-engine-jars.yml of humemai/arcadedb-embedded-python on a GitHub runner,
# fetched by repros/fetch-jars.sh): NO laptop cores, up to 45 min each, staggered 150 s so that each jars-ci.sh finds its own run. Reuses ~/build-scratch/jars-<sha10> when its
# BUILD-INFO.txt names the full commit. Output: ~/build-scratch/verify-10863-20261101/jars-<sha10>.out. Exit 0 only when all three folders hold their commit.
# This dispatches GitHub Actions runs on our own repo (humemai/arcadedb-embedded-python); it is not a MEASURE job and needs no queue slot.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/shas.sh"
O=$HOME/build-scratch/verify-10863-20261101; mkdir -p "$O"
pids=(); names=(); i=0
for full in "$PARENT" "$MERGE" "$MAIN"; do
  s=${full:0:10}
  if grep -q "$full" "$HOME/build-scratch/jars-$s/BUILD-INFO.txt" 2>/dev/null; then echo "jars-$s: present"; continue; fi
  ( sleep $((i * 150)); timeout 4500 bash "$H/jars-ci.sh" "$s" "$full" ) > "$O/jars-$s.out" 2>&1 &
  pids+=($!); names+=("$s"); i=$((i + 1))
done
bad=0
for k in "${!pids[@]}"; do wait "${pids[$k]}" || { echo "jars-${names[$k]}: FAILED, see $O/jars-${names[$k]}.out"; bad=1; }; done
for full in "$PARENT" "$MERGE" "$MAIN"; do
  s=${full:0:10}
  grep -q "$full" "$HOME/build-scratch/jars-$s/BUILD-INFO.txt" 2>/dev/null && echo "jars-$s: ok" || { echo "jars-$s: MISSING"; bad=1; }
done
exit $bad
