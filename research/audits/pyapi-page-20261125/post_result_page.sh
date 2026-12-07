#!/usr/bin/env bash
# Post POST-result-page.md (plan A) once as a comment on humemai/mmdbbench#183. Idempotent: nothing is posted when a comment on the issue already starts with the same first line.
# The text is checked first (dashes, private paths, the key file name, "we", "owner", size); a failed check or a failed read of the issue ends the script before the post.
#   bash post_result.sh --dry-run     checks and the lookup only
#   bash post_result.sh               checks, lookup, post, read back
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
FILE=POST-result-page.md
REPO=humemai/mmdbbench
ISSUE=183
[ -s "$FILE" ] || { echo "missing or empty: $FILE" >&2; exit 1; }
first=$(sed -n 1p "$FILE")
case "$first" in "# Result: "*) ;; *) echo "the first line is not the result title: $first" >&2; exit 1 ;; esac
failed=0
refuse() {  # refuse LABEL GREP_FLAGS PATTERN
  if grep -qs "$2" -e "$3" "$FILE"; then
    echo "check failed: $1" >&2
    grep -n "$2" -e "$3" "$FILE" | head -3 >&2
    failed=1
  fi
}
refuse "em or en dash" -E $'\xe2\x80\x94|\xe2\x80\x93'
refuse "private path" -E '(~/|/home/|build-scratch|\.notes|\.\./)'
refuse "key file name" -iE '(\.tokens|anthropic_token)'
refuse "we, us or our" -iwE '(we|us|our|ours|ourselves)'
refuse "owner" -iwE 'owner'
refuse "AUDIT.md" -E 'AUDIT\.md'
size=$(wc -c < "$FILE")
[ "$size" -lt 65000 ] || { echo "too long for one comment: $size bytes" >&2; failed=1; }
[ "$failed" -eq 0 ] || exit 1
echo "checks passed: $FILE, $size bytes"
lines() { gh api "repos/$REPO/issues/$ISSUE/comments" --paginate --jq '.[] | .body | split("\n")[0] | rtrimstr("\r")'; }
existing=$(lines)
if grep -qxF -e "$first" <<<"$existing"; then
  echo "already posted: a comment on $REPO#$ISSUE starts with this line; nothing done"
  exit 0
fi
if [ "${1:-}" = "--dry-run" ]; then
  echo "dry run: would post $FILE on $REPO#$ISSUE"
  exit 0
fi
gh api --method POST "repos/$REPO/issues/$ISSUE/comments" -F "body=@$FILE" --jq .html_url
after=$(lines)
n=$(grep -cxF -e "$first" <<<"$after")
[ "$n" -eq 1 ] || { echo "after the post, $n comments start with the title line: check the issue" >&2; exit 1; }
echo "posted once and read back"
