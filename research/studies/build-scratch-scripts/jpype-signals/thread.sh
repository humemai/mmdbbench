#!/bin/bash
# usage: thread.sh N  -> dumps issue/PR N of jpype-project/jpype (REST GET only) to threads/N.txt and stdout
set -u
N=$1
D=$BUILD_SCRATCH/jpype-signals/threads
R=repos/jpype-project/jpype
{
gh api $R/issues/$N --jq '"#\(.number) \(.title)\nstate: \(.state) \(.state_reason // "") created: \(.created_at) updated: \(.updated_at) closed: \(.closed_at // "-") author: \(.user.login) pr: \(.pull_request.url // "no") labels: \([.labels[].name]|join(","))\n\n\(.body // "")"'
printf '\n----- COMMENTS -----\n'
gh api --paginate $R/issues/$N/comments --jq '.[] | "[\(.user.login) \(.created_at) updated \(.updated_at)]\n\(.body)\n"'
if gh api $R/pulls/$N >/dev/null 2>&1; then
 printf '\n----- PR META -----\n'
 gh api $R/pulls/$N --jq '"head: \(.head.label) \(.head.sha)  base: \(.base.ref) merged: \(.merged) merged_at: \(.merged_at // "-") mergeable: \(.mergeable) commits: \(.commits) files: \(.changed_files) +\(.additions) -\(.deletions)"'
 printf -- '--- files\n'
 gh api --paginate $R/pulls/$N/files --jq '.[] | "\(.status) \(.filename) +\(.additions) -\(.deletions)"'
 printf -- '--- review comments\n'
 gh api --paginate $R/pulls/$N/comments --jq '.[] | "[\(.user.login) \(.created_at) \(.path):\(.line // .original_line)]\n\(.body)\n"'
 printf -- '--- reviews\n'
 gh api --paginate $R/pulls/$N/reviews --jq '.[] | select(.body != "") | "[\(.user.login) \(.state) \(.submitted_at)]\n\(.body)\n"'
fi
printf '\n----- TIMELINE CROSS-REFS -----\n'
gh api --paginate $R/issues/$N/timeline --jq '.[] | select(.event=="cross-referenced") | "xref from #\(.source.issue.number) (\(.source.issue.state)) \(.source.issue.title)"'
} > $D/$N.txt 2>&1
cat $D/$N.txt
