#!/usr/bin/env bash
# REMOVE WHEN: the bindings-post1-glue-ab-laptop study (README.md here) is finished.
# release.sh: lifts the skip marker of this study (repros/laptop-night-queue-20261022/skip/bindings-post1-glue-ab-laptop-20261109@ab) when, and only when, EVERY check passes:
#   1. the four candidate variables are set (environment or candidate.env), both wheels exist and match their sha256, and neither is the released 26.11.1 wheel (exit 4 names every problem);
#   2. prep.sh unpacks all four wheels and every tree hash is recorded;
#   3. the engine byte-identity guard (tools/post1_identity_check.py, DECISIONS #297) passes for the native pair and for the JVM pair (rc 0 for both);
#   4. dry/SMOKE-OK exists and is newer than every script of this folder (the untimed smoke test, smoke.sh, saw every API call of glue_ab.py accepted by the released trees and every figure scored);
#   5. tools/check_timed_runners.sh exits 0.
# Light: reads files, unpacks wheels, runs the guard; never starts a benchmark. Every step is chained with && or an explicit exit; the marker is removed last.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
B=$(cd "$H/../.." && pwd)
ID=bindings-post1-glue-ab-laptop-20261109@${GLUE_OUT:-ab}   # GLUE_OUT=ab2 for the second run (candidate-4)
SKIP=$H/../laptop-night-queue-20261022/skip/$ID
no() { echo "release.sh: NOT RELEASED: $*" >&2; exit 1; }
glue_load_candidate
if ! prob=$(glue_candidate_check); then printf 'release.sh: NOT RELEASED, the candidate is not ready:\n%s\n' "$prob" >&2; exit 4; fi
bash "$H/prep.sh" all || no "prep.sh failed"
uv run --no-project python -I "$B/tools/post1_identity_check.py" "$WHL_A_native" "$GLUE_B_NATIVE_WHL" || no "engine identity guard failed for the native pair (rc $?)"
uv run --no-project python -I "$B/tools/post1_identity_check.py" "$WHL_A_jvm" "$GLUE_B_JVM_WHL" || no "engine identity guard failed for the JVM pair (rc $?)"
[ -e "$H/dry/SMOKE-OK" ] || no "dry/SMOKE-OK is missing: run smoke.sh through the heavy lane first"
for f in glue_ab.py run_ab.sh run_one.sh score.py env.sh prep.sh; do [ "$H/dry/SMOKE-OK" -nt "$H/$f" ] || no "$f is newer than dry/SMOKE-OK: the smoke test must run again"; done
bash "$B/tools/check_timed_runners.sh" || no "tools/check_timed_runners.sh flagged a runner"
[ -e "$SKIP" ] && rm -f "$SKIP" && echo "release.sh: RELEASED $ID (skip marker removed)" || echo "release.sh: all checks passed, no skip marker to remove ($SKIP)"
