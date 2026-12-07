#!/usr/bin/env bash
# k28-archive.sh KITDIR COMMIT: put src/main and src/bench of exactly that tiervec commit into the kit (git archive), and check them against it.
set -euo pipefail
kit="$1"
sha="$2"
repo=$REPOS/humemai/tiervec
[ "$(git -C "$repo" rev-parse "$sha^{commit}")" = "$sha" ]
rm -rf "$kit/src"
git -C "$repo" archive --format=tar "$sha" src/main src/bench | tar -x -C "$kit"
# every file of the two trees is in the kit with the blob of the commit, and the kit has nothing else under src
want=$(git -C "$repo" ls-tree -r "$sha" -- src/main src/bench | awk '{print $3" "$4}' | LC_ALL=C sort -k2)
have=$(cd "$kit" && find src -type f | LC_ALL=C sort | while read -r f; do printf '%s %s\n' "$(git hash-object "$f")" "$f"; done)
[ "$want" = "$have" ] || { echo "the kit's src differs from $sha" >&2; exit 1; }
echo "src of $kit equals $sha: $(printf '%s\n' "$have" | wc -l) files"
