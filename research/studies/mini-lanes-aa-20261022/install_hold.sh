#!/usr/bin/env bash
# REMOVE WHEN: the mini lanes A/A result is read. Run ON MINI by launch.sh (never while qMA02 has ended): patches stage_lib.sh, then starts calib_aa.sh detached.
# Refuses when qMA02 already ended, when a driver already runs, or when its inputs are missing. Writes nothing else. `install_hold.sh --check` changes nothing.
set -eu
AB=$HOME/ab-2610; H=$AB/repros/mini-lanes-aa-20261022; S=$HOME/STATUS.txt; RES=$AB/out/mini-lanes-aa-20261022
grep -qx "qMA02 ALL-DONE" "$S" && { echo "REFUSED: qMA02 already ended (qMA03 may be running)"; exit 2; }
pgrep -f '[c]alib_aa.sh' > /dev/null && { echo "REFUSED: calib_aa.sh already runs"; exit 2; }
[ -e "$RES/DONE" ] && { echo "REFUSED: $RES/DONE exists (a run finished; move the folder first)"; exit 2; }
[ -s "$AB/conf/wheel-26.10.2" ] && [ -f "$(cat "$AB/conf/wheel-26.10.2")" ] || { echo "REFUSED: conf/wheel-26.10.2 or its wheel is missing"; exit 2; }
[ -x "$AB/bin/uv" ] && [ -s "$AB/tools/ab.py" ] && [ -s "$AB/tools/mini_noise.py" ] && [ -s "$AB/tools/quiet_gate.py" ] || { echo "REFUSED: tools/uv missing"; exit 2; }
for f in calib_aa.sh install_hold.sh py.sh; do bash -n "$H/$f"; done; python3 -I -c "import ast,sys; [ast.parse(open(sys.argv[1] + '/' + f).read()) for f in ('aa_mix.py', 'score.py', 'patch_stage_lib.py')]" "$H"
[ "${1:-}" = "--check" ] && { echo "check ok (nothing changed)"; exit 0; }
cp -n "$AB/lib/stage_lib.sh" "$AB/lib/stage_lib.sh.bak-20261022"
python3 -I "$H/patch_stage_lib.py" "$AB/lib/stage_lib.sh"
mkdir -p "$RES"
setsid nohup bash "$H/calib_aa.sh" >> "$H/driver.out" 2>&1 < /dev/null &
for i in 1 2 3 4 5 6 7 8 9 10; do sleep 1; [ -s "$AB/conf/hold-calib-aa" ] && [ -d "/proc/$(cat "$AB/conf/hold-calib-aa")" ] && break; done
[ -s "$AB/conf/hold-calib-aa" ] && [ -d "/proc/$(cat "$AB/conf/hold-calib-aa")" ] || { echo "FAILED: driver did not start, see $H/driver.out"; exit 3; }
grep -qx "qMA02 ALL-DONE" "$S" && echo "WARNING: qMA02 ended while installing; check STATUS.txt (qMA03 may have started before the hold)"
echo "installed: driver PID $(cat "$AB/conf/hold-calib-aa"), hold file $AB/conf/hold-calib-aa, results $RES"
