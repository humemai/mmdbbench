#!/bin/bash
# light dump: issue + comments + xrefs, REST GET only
R=repos/jpype-project/jpype
D=$BUILD_SCRATCH/jpype-signals/light
mkdir -p $D
for N in $(cat $BUILD_SCRATCH/jpype-signals/cand.txt); do
  [ -s $D/$N.txt ] && continue
  {
  gh api $R/issues/$N --jq '"#\(.number) \(.title)\nstate: \(.state) \(.state_reason // "") created: \(.created_at) updated: \(.updated_at) closed: \(.closed_at // "-") author: \(.user.login) pr: \(.pull_request.url // "no")\n\n\(.body // "")"'
  printf '\n----- COMMENTS -----\n'
  gh api --paginate $R/issues/$N/comments --jq '.[] | "[\(.user.login) \(.created_at)]\n\(.body)\n"'
  printf '\n----- XREFS -----\n'
  gh api --paginate $R/issues/$N/timeline --jq '.[] | select(.event=="cross-referenced") | "xref from #\(.source.issue.number) (\(.source.issue.state)) \(.source.issue.title)"'
  } > $D/$N.txt 2>&1
done
echo done > $D/_DONE
