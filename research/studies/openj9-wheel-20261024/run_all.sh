#!/usr/bin/env bash
# run_all.sh OUTDIR : untimed-indicative comparison, 4 arms x 4 workloads x 3 reps, arm order rotated per rep.
# Arms: T Temurin JVM wheel, S Semeru JVM wheel, C Semeru + -Xshareclasses (cache warmed once first), N native wheel.
# Stops nonzero (exit 1) after 3 consecutive processes with no RESULT line, and (exit 4) when a process reports a VM other than the intended one.
# Raw per-process output (stdout+stderr, unfiltered) in OUTDIR/raw/; results.tsv = rep arm workload name value unit vm; DONE marker holds the exit code.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; OUT=${1:?outdir}; mkdir -p "$OUT/raw"; : > "$OUT/results.tsv"; empty=0
fin() { echo "$1" > "$OUT/DONE"; exit "$1"; }
want() { case $1 in T) echo "OpenJDK_64-Bit_Server_VM";; S|C) echo "Eclipse_OpenJ9_VM";; N) echo "native-isolate";; esac; }
run() { # rep arm wl
  local rep=$1 arm=$2 wl=$3 log="$OUT/raw/$1.$2.$3.log"
  "$H/run_one.sh" "$arm" "$wl" > "$log" 2>&1; local rc=$?
  local n; n=$(grep -a -c '^RESULT ' "$log")
  if [ "$n" -eq 0 ]; then empty=$((empty+1)); echo "no RESULT line: rep=$rep arm=$arm wl=$wl rc=$rc (consecutive $empty)" >&2; [ $empty -ge 3 ] && fin 1; return; fi
  empty=0
  grep -a -q "^CHECK ok $wl" "$log" || echo "WARN no CHECK ok: rep=$rep arm=$arm wl=$wl rc=$rc" >&2
  grep -a '^RESULT ' "$log" | while read -r _ name val unit vmf; do printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$rep" "$arm" "$wl" "$name" "$val" "$unit" "${vmf#vm=}"; done >> "$OUT/results.tsv"
  local vm; vm=$(grep -a '^RESULT ' "$log" | head -1 | sed 's/.* vm=//')
  case "$vm" in "$(want "$arm")"*) ;; *) echo "WRONG VM: arm=$arm got '$vm'" >&2; fin 4;; esac
  echo "ok rep=$rep arm=$arm wl=$wl rc=$rc results=$n vm=$vm"
}
echo "warming shared class cache (arm C, cold workload, not recorded)"
"$H/run_one.sh" C cold > "$OUT/raw/warm.C.cold.log" 2>&1; "$H/run_one.sh" C oltp > "$OUT/raw/warm.C.oltp.log" 2>&1
grep -a -q '^RESULT ' "$OUT/raw/warm.C.cold.log" || { echo "warm run produced no RESULT" >&2; fin 1; }
ORDERS=("T S C N" "S C N T" "C N T S")
for rep in 1 2 3; do
  for arm in ${ORDERS[$((rep-1))]}; do for wl in cold oltp sql graph; do run $rep $arm $wl; done; done
done
echo "all done"; fin 0
