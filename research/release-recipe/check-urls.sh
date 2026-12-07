#!/bin/bash
# sequential external link check: HTTP status of every URL (GET, follow redirects, 15 s timeout)
while read -r u; do
  case "$u" in http://127.0.0.1*|http://localhost*) echo "SKIP $u"; continue;; esac
  code=$(curl -s -o /dev/null -L -m 15 -A 'Mozilla/5.0 link-check' -w '%{http_code}' "$u")
  echo "$code $u"
  sleep 0.3
done < "$1"
