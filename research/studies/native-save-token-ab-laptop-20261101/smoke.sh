#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished and its verdict is posted on the ArcadeData/arcadedb-python issue and PR of the save() lost-update fix and folded into DECISIONS.
# smoke.sh (written 2026-11-01, NOT RUN): the branch fix/native-save-version (worktree $WT, local commit 8e11677) against two native wheels. Untimed, a MEASURE-QUEUE line, after build/04-verify.sh.
#  1. the NEW wheel (build/ output, bindings 8e11677): the four new tests of tests/test_graph_api.py and the whole files test_graph_api.py, test_core.py, test_native_point_read.py, test_native_codec_loads.py must pass;
#  2. the PRE-FIX wheel (matched pair, main dd45b53947): the four new tests: the two stale-save tests must FAIL (the lost update goes through), the "saved for the first time can be saved again" control must PASS.
#     The two-saves-in-a-row test is ADVISORY: read by hand, it also passes on the old wheel (no check there to trip), so it is recorded, not required (the brief expected it to fail; the test body does not say why it would).
# smoke.out ends with SMOKE OK or SMOKE UNEXPECTED. It does not touch the timed study's skip marker: release.sh does (after the dry run on the real wheels).
set -u
H=$(cd "$(dirname "$0")" && pwd); WT=${WT:-$BUILD_SCRATCH/wt-save-version}
NB=$BUILD_SCRATCH/native-save-token-8e11677
NEW=$NB/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
OLD=$BUILD_SCRATCH/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
G=tests/test_graph_api.py
T1=$G::test_save_refuses_to_overwrite_a_record_changed_after_it_was_read
T2=$G::test_save_refuses_a_stale_record_from_a_query_result
T3=$G::test_two_saves_in_a_row_by_one_record_object_both_succeed
T4=$G::test_record_saved_for_the_first_time_can_be_saved_again
OUT=$H/smoke.out
: > "$OUT"
say() { printf '%s\n' "$*" >> "$OUT"; }
bad() { say "$*"; say "SMOKE UNEXPECTED"; exit 1; }
[ -s "$NB/04.done" ] || bad "no verified new wheel ($NB/04.done missing)"
for w in "$NEW" "$OLD"; do [ -f "$w" ] || bad "missing wheel $w"; done
cd "$WT" || bad "no worktree $WT"
head=$(git rev-parse HEAD); case $head in 8e11677*) ;; *) bad "worktree HEAD is $head, not 8e11677";; esac
say "branch $(git rev-parse --abbrev-ref HEAD) commit $head, dirty files: $(git status --porcelain | wc -l)"
say "new wheel $(sha256sum "$NEW" | cut -c1-16)  old wheel $(sha256sum "$OLD" | cut -c1-16)"
run() { uv run --no-project --python 3.12 --with "$1" --with pytest --with numpy --with jpype1 python -m pytest "${@:2}" -p no:cacheprovider -q -rA; }
# 1. new wheel
run "$NEW" tests/test_graph_api.py tests/test_core.py tests/test_native_point_read.py tests/test_native_codec_loads.py > "$H/smoke-new.log" 2>&1
rc=$?
say "new wheel: rc=$rc; $(grep -a -E '^=+ .*(passed|failed|error).* =+$|^[0-9]+ (passed|failed)' "$H/smoke-new.log" | tail -n 1)"
[ "$rc" = 0 ] || bad "new wheel: the files do not pass (smoke-new.log)"
for t in "$T1" "$T2" "$T3" "$T4"; do
  [ "$(grep -a -c "^PASSED $t\$" "$H/smoke-new.log")" -ge 1 ] || bad "new wheel: $t did not run to PASSED (smoke-new.log)"
done
say "new wheel: the four new tests PASSED"
# 2. pre-fix wheel
run "$OLD" "$T1" "$T2" "$T3" "$T4" > "$H/smoke-old.log" 2>&1
say "pre-fix wheel: rc=$?"
res() { grep -a -E "^(PASSED|FAILED|ERROR) $1" "$H/smoke-old.log" | cut -d' ' -f1 | head -n 1; }
r1=$(res "$T1"); r2=$(res "$T2"); r3=$(res "$T3"); r4=$(res "$T4")
say "pre-fix wheel: stale save after lookup ${r1:-none} (want FAILED); stale query-row save ${r2:-none} (want FAILED); two saves in a row ${r3:-none} (advisory); created record saved again ${r4:-none} (want PASSED)"
[ "$r1" = FAILED ] && [ "$r2" = FAILED ] && [ "$r4" = PASSED ] || bad "pre-fix wheel: not the expected outcome (smoke-old.log)"
say "SMOKE OK"
