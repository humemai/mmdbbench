#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# prs_between.sh [REPO]: lists, from the git history of the bindings (default clone $REPOS/humemai/arcadedb-python, remote origin = ArcadeData/arcadedb-python), the first-parent commits between the release tags of the arms of the study
# (26.11.1 -> 26.11.1.post1 -> 26.11.1.post2 -> 26.11.1.post3) and the PR numbers each one names, one section per range. Output goes to stdout; the study keeps it as prs-between.txt (read by score.py and hashed into arms.txt).
# Read only: `git log` and `git rev-list` on tags, nothing is fetched or changed. A tag that does not exist stops the script (exit 1).
set -euo pipefail
R=${1:-$REPOS/humemai/arcadedb-python}
prev=26.11.1
for t in 26.11.1.post1 26.11.1.post2 26.11.1.post3; do
  git -C "$R" rev-parse --verify --quiet "$prev^{commit}" > /dev/null && git -C "$R" rev-parse --verify --quiet "$t^{commit}" > /dev/null || { echo "prs_between.sh: tag $prev or $t missing in $R" >&2; exit 1; }
  echo "## $prev ($(git -C "$R" rev-parse "$prev^{commit}")) .. $t ($(git -C "$R" rev-parse "$t^{commit}")): $(git -C "$R" rev-list --first-parent --count "$prev..$t") first-parent commits"
  git -C "$R" log --first-parent --reverse --format='%h %ad %s' --date=short "$prev..$t" | while IFS= read -r line; do
    prs=$(printf '%s' "$line" | grep -o '#[0-9][0-9]*' | sort -u | tr '\n' ' ' || true)
    printf '%s | PRs/issues named: %s\n' "$(printf '%s' "$line" | cut -c1-150)" "${prs:-none}"
  done
  echo
  prev=$t
done
