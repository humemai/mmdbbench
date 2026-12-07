#!/usr/bin/env bash
# rehearse.sh <new work folder on disk>: the stand-in dry run of the whole pilot on the laptop. The study folder is built by build.sh, every claim is started as
# the Worker starts it (`bash ./run_ab.sh` with OUT and HUMEM_HOST_*), the two compare claims of a stage at once. standin_runner.py replaces the cell, a stub
# replaces the container program, no affinity is set, temperature and throttle counters are files. No engine is loaded and nothing is measured.
# Exit 0 when every scenario ends as expected.
set -euo pipefail
NOTES="$(cd "$(dirname "$0")/.." && pwd)"
W="${1:?usage: rehearse.sh <new work folder>}"
test ! -e "$W"
mkdir -p "$W/thr" "$W/bin"
W="$(cd "$W" && pwd)"
ln -s "$(uv python find 3.14)" "$W/bin/python3"
export PATH="$W/bin:$PATH"
bash "$NOTES/build.sh" "$W/built"
S="$W/built/pilot164b-lanes-20261127"
chmod +x "$NOTES/standin/docker"
echo 40000 >"$W/temp"
for c in 12 13 14 15; do
    mkdir -p "$W/thr/cpu$c/thermal_throttle"
    echo 0 >"$W/thr/cpu$c/thermal_throttle/core_throttle_total_time_ms"
    echo 0 >"$W/thr/cpu$c/thermal_throttle/package_throttle_total_time_ms"
done
export PILOT_NO_PIN=1 PILOT_TEMP_FILE="$W/temp" PILOT_THROTTLE_ROOT="$W/thr" PILOT_RENDEZVOUS_S=40 PILOT_READY_S=40 \
    PILOT_DOCKER="$NOTES/standin/docker" PILOT_CELL_RUNNER="python3 $NOTES/standin/standin_runner.py" STANDIN_STUDY="$S" STANDIN_SLEEP_S=0.8 PYTHONDONTWRITEBYTECODE=1
J() { nice -n 19 uv run --no-project --python 3.12 python -I -B "$S/judge.py" "$@" --allow-test-hooks; }
fails=0
expect() { # expect <wanted rc> <got rc> <what>
    if [ "$1" = "$2" ]; then echo "== as expected: $3 (rc $2)"; else echo "== UNEXPECTED: $3 ended rc $2, expected $1"; fails=$((fails + 1)); fi
}
claim() { # claim <study dir> <OUT> <lane> <cpus> <class or ->: one claim as the Worker starts it; prints nothing, returns its rc
    local dir="$1" out="$2" lane="$3" cpus="$4" cls="$5" rc=0
    [ "$cls" = - ] && cls=""
    (cd "$dir" && env OUT="$out" HUMEM_HOST_LANE="$lane" HUMEM_HOST_CPUS="$cpus" HUMEM_HOST_CELL_CLASS="$cls" bash ./run_ab.sh) >"$W/log-$(basename "$dir")-$out.txt" 2>&1 || rc=$?
    return "$rc"
}
solo() { local rc=0; claim "$S" "$1-solo" solo 12-15 - || rc=$?; expect 0 "$rc" "claim $1-solo"; }
pair() { # the two compare claims of a stage, at once
    local r1=0 r2=0 p1 p2
    claim "$S" "$1-c1" compare1 12 - &
    p1=$!
    claim "$S" "$1-c2" compare2 13 compute &
    p2=$!
    wait "$p1" || r1=$?
    wait "$p2" || r2=$?
    expect 0 "$r1" "claim $1-c1"
    expect 0 "$r2" "claim $1-c2"
}
echo "### 0. refusals before the smoke"
rc=0; claim "$S" r1-solo solo 12-15 - || rc=$?; expect 4 "$rc" "a data claim before the smoke wrote the image lock"
rc=0; claim "$S" m-c1 compare2 13 compute || rc=$?; expect 2 "$rc" "a claim on another lane than its order says"
rc=0; claim "$S" m-c2 compare2 13 - || rc=$?; expect 2 "$rc" "a claim with another class than its order says"
rc=0; claim "$S" nothing solo 12-15 - || rc=$?; expect 2 "$rc" "a label that is in no order"
echo "### 1. the smoke"
solo m
pair m
rc=0; J smoke "$S" || rc=$?; expect 0 "$rc" "the smoke is judged OK"
echo "### 2. the data rounds in the order of claims.tsv (queue calls Q1 and Q2)"
for step in s:r1 c:r1 c:r2 s:r2 s:r3 c:r3 c:r4 s:r4 s:r5 c:r5 c:r6 s:r6; do
    if [ "${step%%:*}" = s ]; then solo "${step#*:}"; else pair "${step#*:}"; fi
done
J report "$S" >"$W/report-clean.txt"
grep -E '^(CLASS|  TARGET)|total ' "$W/report-clean.txt"
expect 3 "$(grep -c '^CLASS .*: PASS' "$W/report-clean.txt")" "all three classes PASS on the clean stand-in"
expect "" "$(J need-topup "$S")" "no top-up needed"
rc=0; J heat "$S" || rc=$?; expect 0 "$rc" "heat reading without throttle"
echo "### 3. a shifted arm: the busy arm of one disk cell 12 percent slower"
cp -a "$S" "$W/shift"
nice -n 19 uv run --no-project --python 3.12 python -I -B "$NOTES/standin/edit_rows.py" "$W/shift" shift .arangodb_graph.oltp.strict.compute 1.12
nice -n 19 uv run --no-project --python 3.12 python -I -B "$S/judge.py" report "$W/shift" --allow-test-hooks >"$W/report-shift.txt"
grep -E '^CLASS' "$W/report-shift.txt"
expect 1 "$(grep -c '^CLASS disk I/O: FAIL' "$W/report-shift.txt")" "the shifted class FAILs"
echo "### 4. two throttled runs of one cell: invalid, top-up asked, the top-up round runs and is counted"
nice -n 19 uv run --no-project --python 3.12 python -I -B "$NOTES/standin/edit_rows.py" "$S" throttle p.r2.mongodb_graph.oltp.idle 60000
nice -n 19 uv run --no-project --python 3.12 python -I -B "$NOTES/standin/edit_rows.py" "$S" throttle p.r4.mongodb_graph.oltp.solo 60000
expect mongodb_graph.oltp "$(J need-topup "$S")" "the throttled target needs a top-up"
nice -n 19 uv run --no-project --python 3.12 python -I -B "$NOTES/plan.py" topup 1 mongodb_graph.oltp --out "$S"
solo t1
pair t1
expect mongodb_graph.oltp "$(J need-topup "$S")" "after one top-up the idle arm still has five pairs"
nice -n 19 uv run --no-project --python 3.12 python -I -B "$NOTES/plan.py" topup 2 mongodb_graph.oltp --out "$S"
solo t2
pair t2
expect "" "$(J need-topup "$S")" "after the second top-up nothing is needed"
J report "$S" >"$W/report-topup.txt"
grep -E 'TARGET|^CLASS|throttled|total ' "$W/report-topup.txt" || true
expect 2 "$(grep -c 'throttled 60000 ms' "$W/report-topup.txt")" "both throttled runs are listed"
echo "### 5. too few pairs: UNDECIDED"
nice -n 19 uv run --no-project --python 3.12 python -I -B "$NOTES/standin/edit_rows.py" "$W/shift" drop .composed_qdrant_neo4j.atomicity.idle 2
nice -n 19 uv run --no-project --python 3.12 python -I -B "$S/judge.py" report "$W/shift" --allow-test-hooks >"$W/report-drop.txt"
expect 1 "$(grep -c '^CLASS compute: UNDECIDED' "$W/report-drop.txt")" "four pairs in an arm leave the class UNDECIDED"
echo "### 6. a moved image and an edited file are refused"
rc=0; STANDIN_MOVED_IMAGE=dbbench:client claim "$S" r2-solo solo 12-15 - || rc=$?; expect 4 "$rc" "an image id that differs from the lock"
cp -a "$S" "$W/edited"
echo "# edit" >>"$W/edited/pilot_run.py"
rc=0; claim "$W/edited" r1-solo solo 12-15 - || rc=$?; expect 2 "$rc" "an edited study file"
echo "### 7. one compare lane never starts: the rendezvous fails (exit 4), and the same claims with -r2 run"
A="$W/built/alone" # beside the study, so that it finds the image lock
cp -a "$S" "$A"
rm -rf "$A"/m-* "$A/sync" "$A"/r[1-6]-* "$A"/t[12]-*
rc=0; PILOT_RENDEZVOUS_S=5 claim "$A" r1-c1 compare1 12 - || rc=$?; expect 4 "$rc" "compare1 without compare2"
grep -q 'rendezvous failed' "$W/log-alone-r1-c1.txt" && echo "== the log says: rendezvous failed"
r1=0; r2=0
claim "$A" r1-c1-r2 compare1 12 - &
p1=$!
claim "$A" r1-c2-r2 compare2 13 compute &
p2=$!
wait "$p1" || r1=$?
wait "$p2" || r2=$?
expect 0 "$r1" "r1-c1-r2"
expect 0 "$r2" "r1-c2-r2"
if [ "$fails" = 0 ]; then echo "REHEARSAL OK"; else echo "REHEARSAL FAILED: $fails"; exit 1; fi
