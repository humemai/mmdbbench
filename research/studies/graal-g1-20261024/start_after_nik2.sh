#!/usr/bin/env bash
# start_after_nik2.sh: second re-run of the G1 chain, once the NIK parallel-GC chain is finished and idle.
# What the chain (chain.sh -> build.sh -> probe.sh) now does, in order, all through quiet_build with NEED_GB declared (16 for the toolchain, 19 for the server builds):
#   1. rebuild native-image with components ni,tflsm (adds the Truffle SVM macro that truffle-api 25.0.2 asks for: --macro:truffle-svm), G1 patch kept;
#   2. verify-macro (native-image --macro:truffle-svm --version, macro listed, HelloWorld with the macro), smoke (serial vs G1), truffle-precheck (tiny image with
#      truffle-api/-runtime 25.0.2 from Maven, serial and G1; verdict in $W/out/polyglot-mode: truffle, or exclude = both arms built without Truffle/JS);
#   3. probe.sh: server native build of both arms, the 100k smoke load and the two 3M-vertex runs.
# Waits until ../nik-parallel-gc-20261025/out/chain.out ends with NIK-CHAIN-DONE AND no process of the NIK study is alive (cwd = the NIK dir, argv[1] one of its scripts,
# or a nik-pgc container) AND that file is at least 3 minutes old, twice in a row 60 s apart. The age and idle checks guard against a stale NIK-CHAIN-DONE line
# from an earlier NIK run (NIK's chain.sh truncates the file when it starts; the 09:21 line of 2026-10-25 was such a failed run, BuildKit --chmod).
# quiet_build serialises the heavy slot anyway (NIK 19 GB + this 17 GB > the 20 GB budget).
# Launch: setsid nohup bash start_after_nik2.sh > out/start-nik2.out 2>&1 < /dev/null &      Gives up after 24 h.
# REMOVE WHEN: G1-CHAIN-DONE is in out/chain.out again (this script has then done its job).
A=$(cd "$(dirname "$0")" && pwd); NDIR=$(cd "$A/../nik-parallel-gc-20261025" && pwd); N=$NDIR/out/chain.out; W=${G1_WORK:-$HOME/build-scratch/graal-g1/work}
mkdir -p "$A/out" "$W/logs"
nik_busy() {   # 0 = a NIK process or container is alive. Enumerates /proc (never pgrep a pattern from a shell that carries it in its own argv).
  local p pid a1 cwd
  for p in /proc/[0-9]*; do
    pid=${p#/proc/}; [ "$pid" = "$$" ] && continue
    cwd=$(readlink "$p/cwd" 2>/dev/null) || continue; [ "$cwd" = "$NDIR" ] || continue
    a1=$({ tr '\0' '\n' < "$p/cmdline"; } 2>/dev/null | sed -n 2p)
    case "${a1##*/}" in chain.sh|probe.sh|probe_build.sh|build.sh|quiet_build.sh|start_after_g1.sh) return 0;; esac
  done
  docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^nik-pgc' && return 0
  return 1
}
nik_done() { tail -1 "$N" 2>/dev/null | grep -q '^NIK-CHAIN-DONE' && [ $(( $(date +%s) - $(stat -c %Y "$N") )) -ge 180 ] && ! nik_busy; }
end=$(( $(date +%s) + 24*3600 )); ok=0
while [ "$ok" -lt 2 ]; do
  [ "$(date +%s)" -lt "$end" ] || { echo "$(date -Is) gave up: no idle NIK-CHAIN-DONE after 24 h"; exit 1; }
  if nik_done; then ok=$((ok + 1)); else ok=0; fi
  [ "$ok" -lt 2 ] && sleep 60
done
echo "$(date -Is) $(tail -1 "$N"); NIK idle; starting chain.sh (native-image ni,tflsm rebuild, macro check, precheck, smoke, then probe)"
[ -e "$W/logs/build.out.before-tflsm-20261025" ] || cp "$W/logs/build.out" "$W/logs/build.out.before-tflsm-20261025" 2>/dev/null
cd "$A" && exec bash chain.sh > out/chain.out 2>&1 < /dev/null
