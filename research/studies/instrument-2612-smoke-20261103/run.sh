#!/usr/bin/env bash
# Smoke for humemai/arcadedb-embedded-python#559 (instrument 2026-12) on this laptop's real cgroups. README.md says what and why.
# Runs from a MEASURE-QUEUE line (quiet_build pins this script to HEAVY_CPUS = 8,9 and holds the laptop alone). Never run it by hand:
# CORES.md forbids a heavy job outside the lane.
#   4 runs: l2 oltp micro x {arcadedb_graph_embedded, arcadedb_graph_server} x {BENCH_INSTRUMENT=2026-12, variable unset}.
# Rows go to out/<backend>.<2026-12|unset>.jsonl; the repo's results/ is never touched (the pinned tree is unpacked into a work dir).
set -uo pipefail
STUDY=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OUT=$STUDY/out; LOGS=$STUDY/logs
WT=${WT:-$HOME/build-scratch/wt-instr-2612}
SHA=${SHA:-4c5764e0a1}                      # head of PR #559 when this smoke was written
BENCH=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench
PIN=$(tr -d '[:space:]' < "$BENCH/CURRENT_PIN")          # 26.10.2: the version the stage pins (engine_pin.py)
WHEEL=${WHEEL:-$HOME/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/docker-wheels/arcadedb_embedded-$PIN-cp312-cp312-manylinux_2_34_x86_64.whl}
SERVER_IMAGE=${SERVER_IMAGE:-arcadedata/arcadedb:$PIN}
CPUSET=${BENCH_CPUSET:-8,9}                 # the MEASURE line's HEAVY_CPUS; docker gets the same set
case $CPUSET in   # runner.split_cpuset takes only an 'a-b' range (2026-11-04: the first smoke died on '8,9'); a contiguous list becomes a range
  *,*) IFS=, read -ra _c <<< "$CPUSET"; _lo=${_c[0]}; _hi=${_c[${#_c[@]}-1]}
       [ $((_hi - _lo + 1)) -eq ${#_c[@]} ] || { echo "cpuset $CPUSET is not contiguous: the runner needs an a-b range" >&2; exit 2; }
       CPUSET=$_lo-$_hi;;
esac
WORK=$HOME/build-scratch/instrument-2612-smoke-work
RUNID=$(date +%Y%m%dT%H%M%S)
HELPER=/usr/local/sbin/bench-cgroup-grant
say() { echo "[$(date -Is)] $*"; }
die() { say "ABORT: $*" >&2; exit 2; }

# ---- preflight: everything the cells need, before the first container ----
[ -d "$WT/.git" ] || [ -f "$WT/.git" ] || die "no worktree at $WT"
full=$(git -C "$WT" rev-parse --verify "$SHA^{commit}") || die "$SHA not in $WT"
[ "$(git -C "$WT" rev-parse HEAD)" = "$full" ] || die "worktree HEAD is not $SHA (the PR moved: re-read it and re-pin SHA)"
[ "$(stat -f -c %T /sys/fs/cgroup)" = cgroup2fs ] || die "/sys/fs/cgroup is not cgroup v2"
[ -x "$HELPER" ] || die "$HELPER is not installed (host/README.md): every phase would not be kernel-reset"
sudo -n -l "$HELPER" > /dev/null 2>&1 || die "sudo -n may not run $HELPER for this user"
[ -f "$WHEEL" ] || die "no wheel $WHEEL"
for img in "dbbench:arcadedb-$PIN" "$SERVER_IMAGE" dbbench:client; do docker image inspect "$img" > /dev/null 2>&1 || die "no image $img"; done
[ -d "$HOME/bench-data" ] || die "no $HOME/bench-data"
ls "$OUT"/*.jsonl > /dev/null 2>&1 && die "out/ already holds rows: move them away, a rerun must not mix with them"
mkdir -p "$OUT" "$LOGS" || die "cannot create out/ and logs/"
say "docker containers up before the smoke: $(docker ps -q | wc -l) (a MEASURE job should see 0)"

# ---- the pinned tree, unpacked: results/ lands in WORK, never in the worktree or the repo ----
if [ -e "$WORK" ]; then
  # the server container writes log/ as root: clear root-owned leftovers through a throwaway container first (2026-11-04: an rm -rf that died on
  # them had already removed the stamp, and the next run refused the directory as not ours); the stamp is checked before anything is removed
  if [ -f "$WORK/.instrument-2612-smoke" ]; then
    find "$WORK" -maxdepth 4 -user root -print -quit | grep -q . && { docker run --rm --network none -v "$WORK:/w" alpine:3.20 sh -c 'find /w -user root -mindepth 1 -delete' || die "cannot clear root-owned files in $WORK"; }
    rm -rf "$WORK" || die "cannot clear $WORK"
  else die "$WORK exists and is not ours"; fi
fi
mkdir -p "$WORK" || die "cannot create $WORK"
: > "$WORK/.instrument-2612-smoke" || die "cannot mark $WORK"
git -C "$WT" archive "$full" benchmarks/experiments | tar -x -C "$WORK" || die "git archive failed"
EXP=$WORK/benchmarks/experiments
mkdir -p "$EXP/results" || die "no results dir"
say "tree $full unpacked to $EXP; pin $PIN; wheel $WHEEL; server $SERVER_IMAGE; cpuset $CPUSET; run $RUNID"

fail=0
cell() {  # cell BACKEND MODE   (MODE = 2026-12 | unset)
  local backend=$1 mode=$2 rf="smoke-$1-$2-$RUNID.jsonl" rc n
  local -a ienv=(-u BENCH_INSTRUMENT -u BENCH_DISK_SETTLE_TRIES -u BENCH_DISK_SETTLE_S)   # env wants every -u before any NAME=VALUE
  [ "$mode" = 2026-12 ] && ienv=(-u BENCH_DISK_SETTLE_TRIES -u BENCH_DISK_SETTLE_S BENCH_INSTRUMENT=2026-12)
  say "START $backend $mode"
  ( cd "$EXP" && env "${ienv[@]}" BENCH_ALLOW_DEV=1 BENCH_DATA="$HOME/bench-data" BENCH_HOST=laptop BENCH_CPUSET="$CPUSET" \
      ARCADEDB_WHEEL="$WHEEL" ARCADEDB_SERVER_IMAGE="$SERVER_IMAGE" \
      uv run --no-project --no-config python -u runner.py --lanes l2 --workloads oltp --scale micro --backends "$backend" \
        --reps 1 --tier sweep --workers 1 --results-file "$rf" ) > "$LOGS/$backend.$mode.log" 2>&1
  rc=$?
  n=$(wc -l < "$EXP/results/$rf" 2>/dev/null || echo 0)
  # a served ArcadeDB cell writes its headline row plus the lean-HTTP twin (run_id ..._clientlean_..., CAMPAIGN row 82): want 2 there, 1 elsewhere;
  # check.py reads the headline row only (2026-11-04: the first full smoke counted the twin as an extra row)
  want=1; case $backend in *_server) want=2;; esac
  if [ "$rc" -ne 0 ] || [ "$n" -ne "$want" ]; then say "FAIL $backend $mode: runner rc=$rc, $n row(s), want $want (log $LOGS/$backend.$mode.log)"; fail=1; return; fi
  python3 -I -c 'import json,sys; rows=[l for l in open(sys.argv[1]) if l.strip() and "_client" not in json.loads(l).get("run_id","")]; assert len(rows)==1, len(rows); open(sys.argv[2],"w").write(rows[0])' "$EXP/results/$rf" "$OUT/$backend.$mode.jsonl" \
    || { say "FAIL $backend $mode: cannot extract the headline row"; fail=1; return; }
  say "END   $backend $mode rc=0, $n row(s), headline row kept"
}

# 2026-12 first, then unset, per cell; the laptop is quiet for all four (no timing is reported from this smoke)
for backend in arcadedb_graph_embedded arcadedb_graph_server; do
  cell "$backend" 2026-12
  cell "$backend" unset
done

python3 -I "$STUDY/check.py" "$OUT" > "$LOGS/check.out" 2>&1; chk=$?
cat "$LOGS/check.out"
[ "$fail" -eq 0 ] && [ "$chk" -eq 0 ] && { say "SMOKE PASSED"; exit 0; }
say "SMOKE FAILED (cells failed: $fail, check rc: $chk)"; exit 1
