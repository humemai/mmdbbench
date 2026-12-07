#!/usr/bin/env bash
# check_timed_runners.sh: authoring lint for laptop timed runners (2026-10-23). Lists every script under repros/*/ and nightly/ that pins work to the laptop's timed cores 6,7
# and neither sources repros/laptop-night-queue-20261022/night_lib.sh nor takes ~/build-scratch/laptop-timed.lock itself. Exit 1 when any is flagged, 0 when none.
# Why: 2026-10-23 a study pinned to cores 6-7 ran three hours without the shared lock beside the night queue, and every study of the night was contaminated.
# A script PASSES when its text mentions night_lib.sh, night_take, or laptop-timed.lock (it sources the library or takes the flock itself). It is SKIPPED when
#   - its file name starts with mini_ or has mini-only in it, or its path has a /mini-* directory (mini-only drivers: cores 6,7 there are mini's own, no laptop lock), or
#   - it matches a line of timed_runners.allow (next to this script's parent: bench/timed_runners.allow): `<path glob relative to bench/><TAB><reason>`, one per line. That is the
#     ONE list for old finished studies and for children that only ever run under a parent that holds the lock (the reason says which). No automatic "finished" detection:
#     a marker file (chain.done) can sit in a study that is still being converted, and a lint that silently skips it is the failure this lint exists to prevent.
# A new timed study either sources night_lib.sh (night_take per round, night_gate before each run) or gets an allow line with a reason, in the same change.
# Patterns: taskset -c 6,7 | taskset -c ${CPUS:-6,7} defaults | CPUS=6,7 or any *CPU*/*CORE* variable set to 6,7 | --cpuset-cpus 6,7 (also 6-7, and spaces/quotes/= around them).
# Usage: bash tools/check_timed_runners.sh [-q] [ROOT]   ROOT defaults to the bench dir above this script (tests point it at a fake tree). -q: print only the summary line.
Q=0; [ "${1:-}" = "-q" ] && { Q=1; shift; }
B=${1:-$(cd "$(dirname "$0")/.." && pwd)}; ALLOW=$B/timed_runners.allow
PIN='(taskset[[:space:]]+(-c|--cpu-list)[[:space:]=]*["'"'"']?6[,-]7|[A-Z_]*(CPU|CORE)[A-Z_]*[:=]+-?["'"'"']?6[,-]7|cpuset-cpus[[:space:]=]+["'"'"']?6[,-]7|\{CPUS:-6,7\})'
LOCKED='night_lib\.sh|night_take|laptop-timed\.lock'
flagged=0; scanned=0; allowed=0; mini=0
allow_reason() { # $1 = path relative to bench; prints the reason and returns 0 when an allow line matches
  [ -f "$ALLOW" ] || return 1
  local pat reason
  while IFS=$'\t' read -r pat reason; do
    case "$pat" in ''|'#'*) continue;; esac
    # shellcheck disable=SC2254
    case "$1" in $pat) echo "${reason:-no reason given}"; return 0;; esac
  done < "$ALLOW"; return 1
}
while IFS= read -r f; do
  rel=${f#"$B"/}
  grep -qE "$PIN" "$f" 2>/dev/null || continue
  scanned=$((scanned + 1))
  case "$(basename "$f")" in mini_*|*mini-only*) mini=$((mini + 1)); continue;; esac
  case "/$rel" in */mini-*/*) mini=$((mini + 1)); continue;; esac
  grep -qE "$LOCKED" "$f" && continue
  if r=$(allow_reason "$rel"); then allowed=$((allowed + 1)); continue; fi
  flagged=$((flagged + 1)); [ $Q = 1 ] || printf 'FLAGGED  %s  (pins cores 6,7; no night_lib.sh / laptop-timed.lock; add the lock or a line with a reason to bench/timed_runners.allow)\n' "$rel"
done < <(find "$B/repros" "$B/nightly" -type f \( -name '*.sh' -o -name '*.py' \) -not -path '*/node_modules/*' -not -path '*/.venv/*' -not -path '*/bundle/*' 2>/dev/null | sort)
if [ $flagged = 0 ]; then echo "OK       timed runners: every script pinned to cores 6,7 takes the lock ($scanned pin, $allowed allowlisted, $mini mini-only)"; exit 0; fi
echo "MISSING  timed runners: $flagged script(s) pin cores 6,7 without the shared timed lock ($scanned pin, $allowed allowlisted, $mini mini-only): bash tools/check_timed_runners.sh"; exit 1
