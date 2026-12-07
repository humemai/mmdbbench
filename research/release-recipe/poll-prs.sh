#!/bin/bash
# waits up to 100 minutes for PRs 204 and 206 to merge
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
end=$(( $(date +%s) + 6000 ))
while [ "$(date +%s)" -lt "$end" ]; do
  a=$(gh pr view 206 -R humemai/arcadedb-embedded-python --json state --jq .state 2>&1)
  b=$(gh pr view 204 -R humemai/arcadedb-embedded-python --json state --jq .state 2>&1)
  echo "$(date +%T) 206=$a 204=$b"
  if [ "$a" = MERGED ] && [ "$b" = MERGED ]; then echo BOTH_MERGED; exit 0; fi
  sleep 60
done
echo DEADLINE_REACHED; exit 2
