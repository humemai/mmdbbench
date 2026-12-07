# REMOVE WHEN: the pq-speed study is fetched and scored. mini_job.sh: sourced by env.sh ON MINI when PQ_JOB=in|out (lane mode). Sets the job identity, loads lane_lib.sh (the lane rules of native-ab and jvm-aot: start rule, yield to stage starts, taint detection),
# and defines the hooks that run_one.sh and calib.sh call before and after a container run. Starts nothing.
H=$HERE
case $PQ_JOB in
  in)  STUDY=pq-speed-in-20261022;  TAG=pq-in;  LANE=3; REGIME=IN ;;    # lane 3 = E cores 12,13: the IN regime (no P-core replicate: lane 1 belongs to the stage queue)
  out) STUDY=pq-speed-out-20261022; TAG=pq-out; LANE=2; REGIME=OUT ;;   # lane 2 = P cores 6,8 (SMT siblings 7,9 idle): the OUT regime, the only job that reads the disk heavily
  qm)  STUDY=${QM_STUDY:-quant-matrix-20261023}; TAG=${QM_TAG:-quant-matrix};   # QM_STUDY/QM_TAG: the 2026-10-24 rerun (mini_driver_r2.sh)
       LANE=1; REGIME=IN ;;   # single-lane fallback stage only (LANE_MODE=stage sets lane 1, CPUs 2,4)
  *) echo "PQ_JOB must be in, out or qm" >&2; return 1 ;;
esac
RUN_ONE=$HERE/run_one.sh
. "$HERE/lane_lib.sh"      # OUT=$AB/out/$STUDY (also RES), CPUS/SIBS from LANE, lane_wait, ensure_sampler, lane_begin, lane_finish, stop_requested
pq_pre() { # before EVERY container run (calibration, captune, timed): sampler alive, yield to a stage waiting at its alone gate, lane free; exit 75 when a stop is requested (abort file, conf/skip-TAG, deadline)
  ensure_sampler; lane_wait 1 1 || { echo "pq_pre: stop requested" >&2; exit 75; }; }
pq_post() { # pq_post PREFIX CPUS (timed runs only): something pinned itself onto the lane during the run -> the run is tainted (files renamed, the round has no pair)
  [ -n "${LANE_DRIVER_PID:-}" ] || return 0
  if lpy conflict --cpus "$2" --sibs "$SIBS" --self "$LANE_DRIVER_PID" --pinned-only > "$1.why" 2>&1; then
    mv "$1.txt" "$1.txt.tainted"; mv "$1.meta" "$1.meta.tainted" 2>/dev/null; echo "$(date +%T) $(basename "$1") TAINTED: $(cat "$1.why")" >> "$OUT/driver.log"; fi
  rm -f "$1.why"; }
noise_slice() { python3 -I -c 'import sys,json; t0=float(open(sys.argv[2]).read())-60
for l in open(sys.argv[1]):
    try:
        if json.loads(l)["ts"]>=t0: print(l,end="")
    except Exception: pass' "$NOISE" "$OUT/t_start" > "$OUT/noise-slice.jsonl" 2>/dev/null; }
lane_analyse() { # lane_finish calls this after writing noise-slice.jsonl: score.py with tools/ab.py --noise, on the helper cores
  nice -n 19 taskset -c "$AB_HELPERS" python3 -I "$HERE/score.py" "$OUT" --ab "$AB/tools/ab.py" --noise "$OUT/noise-slice.jsonl" > "$OUT/score-on-mini.txt" 2>&1; }
[ "${LANE_MODE:-}" = stage ] && . "$AB/lanes/stage_mode.sh"   # fallback: single-lane, cool-down-gated stage on lane 1 after qMA06 (lanes/README.md)
