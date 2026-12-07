#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab study is finished. smoke.sh: LAPTOP, UNTIMED proof that the chain runs end to end: pin.sh -> mini_driver.sh (the real lane driver, byte-identical lane_lib.sh/lane_check.py) -> prep.sh -> uv warm-up -> ABBA rounds 0..ROUNDS
# -> to_jsonl.py -> tools/ab.py --noise -> DONE marker. The mini framework is simulated under $SMOKE_DIR/home/ab-2610 (copy of mini-ab-prep/bundle: stage_lib.sh, conf/env.sh, mini_noise.py, quiet_gate.py, ab.py) with HOME pointed at it for the driver only;
# the calibration verdict is a stub (all lanes PASS), the pinned-process and busy checks are relaxed (the laptop is shared), the quiet window is 2 s, sizes are divided by SCALE (default 20), helpers on 14-15, lane CPUS 12,13. Nothing here is a measurement.
# Heavy: run it as `NEED_GB=6 tools/quiet_build.sh bash smoke.sh > smoke.log 2>&1`. Env: SMOKE_DIR, JAR (engine jar; default = the 564fcc964f merge-base engine, which has NO savepoints: then NCHECK=1 and REQUIRE_SAVEPOINT=0), SCALE, PASSES, ROUNDS (default 1).
# FULL=1 SKIP_DRIVER=1: only one unscaled single-pass run per arm (run_one.sh, no gates) to read the wall time of one process (expected-duration estimate).
set -u; H=$(cd "$(dirname "$0")" && pwd); B=$H/../..; REAL=$HOME; SM=${SMOKE_DIR:-$REAL/build-scratch/savepoint-ab-smoke}; SIM=$SM/home; AB=$SIM/ab-2610; mkdir -p "$SM"
echo "SMOKE (untimed, laptop, $(date -Is)): this log proves the chain runs; no number in it is a measurement"
JAR=${JAR:-$REAL/build-scratch/jars-564fcc964f/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar}
if [ -z "${SKIP_PIN:-}" ]; then rm -rf "$SM/pin"; PIN_DIR=$SM/pin PR_SHA=${PR_SHA:-smoke-engine-no-PR} JAR=$JAR "$H/pin.sh" || exit 1; fi
if grep -q 'contains StatementSavepoint.class: True' "$SM/pin/PIN.txt"; then RS=1; NC=2; else RS=0; NC=1; fi
export REQUIRE_SAVEPOINT=$RS NCHECK=$NC
if [ -n "${FULL:-}" ]; then
  "$H/prep.sh" "$SM/pin" "$SM/tree" || exit 1
  for arm in A B; do s=$(date +%s.%N); PIN=$SM/pin TREE=$SM/tree BENCH_WORK=$SM/work SCALE=1 PASSES=${PASSES:-1} CPUS=${CPUS:-12,13} RAW=$SM/full "$H/run_one.sh" $arm > "$SM/full.$arm.txt" 2>&1; e=$(date +%s.%N)
    echo "FULL arm $arm: SCALE=1 PASSES=${PASSES:-1} wall_s $(python3 -c "print(round($e-$s,1))") (laptop, shared, untimed)"; grep -a -E '^RESULT|^CHECK|^INFO pass' "$SM/full.$arm.txt" | cut -c1-230; done
  [ -n "${SKIP_DRIVER:-}" ] && exit 0
fi
rm -rf "$SM/home" "$SM/tree" "$SM/tree.wheel" "$SM/work"; mkdir -p "$AB"/{conf,lib,tools,out,scratch,bin} "$SIM/.config"
cp "$B/mini-ab-prep/bundle/conf/env.sh" "$AB/conf/"; cp "$B/mini-ab-prep/bundle/lib/stage_lib.sh" "$AB/lib/"; cp "$B"/mini-ab-prep/bundle/tools/{ab.py,mini_noise.py,quiet_gate.py} "$AB/tools/"
printf 'export UV_CACHE_DIR=%s UV_PYTHON_INSTALL_DIR=%s\n' "${UV_CACHE_DIR:-$REAL/.cache/uv}" "${UV_PYTHON_INSTALL_DIR:-$REAL/.local/share/uv/python}" >> "$AB/conf/env.sh"
touch "$AB/conf/lanes-allow-pinned-overlap"; CAL=$AB/out/mini-lanes-aa-20261022; mkdir -p "$CAL"
printf 'figure total\n  t3-l1: PASS\n  t3-l2: PASS\n  t3-l3: PASS\n' > "$CAL/score-on-mini.txt"; echo "rc=0 smoke stub $(date -Is)" > "$CAL/DONE"
echo "== driver start $(date +%T)"
env HOME="$SIM" AB="$AB" PIN="$SM/pin" TREE="$SM/tree" BENCH_WORK="$SM/work" LANE_CPUS=12,13 LANE_SIBS= LANE_HELPERS=14-15 LANE_BUSY_MAX=2 LANE_QUIET_ARGS="2 20" \
  ROUNDS=${ROUNDS:-1} MAXR=${ROUNDS:-1} SCALE=${SCALE:-20} PASSES=${PASSES:-2} bash "$H/mini_driver.sh" > "$SM/driver.out" 2>&1; rc=$?
echo "== driver rc=$rc $(date +%T)"; O=$AB/out/savepoint-ab-20261022
for f in arms.txt DONE NOSTART driver.log; do [ -s "$O/$f" ] && { echo "---- $f"; cat "$O/$f"; }; done
for f in A.0 B.0 A.1 B.1; do echo "---- $f.txt"; grep -a -E '^(RESULT|CHECK|INFO)' "$O/$f.txt" 2>/dev/null | cut -c1-260; done
echo "---- $f meta"; cat "$O"/A.1.meta "$O"/B.1.meta 2>/dev/null; echo "---- ab.txt"; grep -E '^==|clean pairs|VERDICT|median' "$O/ab.txt" 2>/dev/null | head -60
p=$(cat "$AB/scratch/sampler.pid" 2>/dev/null); [ -n "$p" ] && grep -q "$AB" /proc/$p/cmdline 2>/dev/null && kill "$p" && echo "sampler $p (started by this smoke) stopped"
touch "$SM/smoke.done"
