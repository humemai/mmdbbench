#!/usr/bin/env bash
# redo_skipped.sh: remove the outputs that run1.sh wrote as "# SKIPPED: memory gate" (the 10 min gate expired because the laptop's MemAvailable stayed low) so the next chain pass runs them.
S=$(cd "$(dirname "$0")" && pwd)
for f in $(grep -l '^# SKIPPED: memory gate' "$S"/out/*/*.txt "$S"/out-extra/*.txt "$S"/ab/*/*.txt 2>/dev/null); do echo "redo: ${f#$S/}"; b=${f%.txt}; rm -f "$b.txt" "$b.raw" "$b.stderr" "$b.orig"; done
