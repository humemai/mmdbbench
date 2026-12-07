#!/usr/bin/env bash
# wait.sh: poll every 5 min until the four logs (before/after x JDK 21/25) hold a RESULT line, deadline 2 h.
H=$(cd "$(dirname "$0")" && pwd); end=$(( $(date +%s) + 7200 ))
while [ "$(date +%s)" -lt "$end" ]; do
  n=0; for f in before-33e4747899-jdk21 before-33e4747899-jdk25 after-abe9a1947d-jdk21 after-abe9a1947d-jdk25; do grep -qs '^RESULT' "$H/out/$f.log" && n=$((n+1)); done
  [ "$n" -eq 4 ] && { echo "all four done $(date)"; exit 0; }
  sleep 300
done
echo "deadline $(date); logs with RESULT: $n"; exit 1
