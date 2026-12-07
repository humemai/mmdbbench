#!/usr/bin/env bash
# first mismatch per view in one output file
for f in "$@"; do echo "== $f"; grep -E "^(start|done)" "$f"; grep "^MISMATCH" "$f" | awk '{v=$3; if(!(v in s)){s[v]=1; print substr($0,1,330)}}'; grep -c "worker exc\|Exception in thread" "$f" | sed 's/^/exceptions: /'; done
