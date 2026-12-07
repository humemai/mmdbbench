#!/usr/bin/env bash
# build_test.sh JDK SHA   (JDK = 21 or 25; SHA = the PR head or its base, both checked out by checkout.sh)
# Env: CPUS (default 8,9; refused when it holds 0-3, 6 or 7), PHASES (default "compactor"; add "mergecheck" for the head only, "full" for the whole jvector-tests suite),
#      PROFILE (default jdk20 = Panama SIMD, no native module), MEM_GB (container limit, default 7), PHASE_TIMEOUT (s per phase, default 3600), MC_* (see MergeCheck.java).
# Output: ~/build-scratch/jvector-777/out/<head|base>-<sha10>-jdk<JDK>/ with one summary line per test class (summary.txt, also printed).
# Starts docker: queue it (MEASURE-QUEUE), do not run it by hand on the laptop.
set -euo pipefail
JDK=${1:?JDK (21 or 25)}; SHA=${2:?SHA}
case $JDK in 21|25) ;; *) echo "JDK must be 21 or 25" >&2; exit 2;; esac
CPUS=${CPUS:-8,9}; PHASES=${PHASES:-compactor}; PROFILE=${PROFILE:-jdk20}; MEM_GB=${MEM_GB:-7}; PHASE_TIMEOUT=${PHASE_TIMEOUT:-3600}
expand() { local p a b; for p in ${1//,/ }; do case $p in *-*) a=${p%-*}; b=${p#*-}; seq "$a" "$b";; *) echo "$p";; esac; done; }
for c in $(expand "$CPUS"); do case $c in 0|1|2|3|6|7) echo "CPUS=$CPUS: never cores 0-3 or 6,7" >&2; exit 4;; esac; done
H=$(cd "$(dirname "$0")" && pwd)
ROOT=$HOME/build-scratch/jvector-777
which=""
for w in head base; do
  [ -d "$ROOT/$w" ] && [ "$(git -C "$ROOT/$w" rev-parse HEAD)" = "$SHA" ] && which=$w
done
[ -n "$which" ] || { echo "SHA $SHA is neither the head nor the base worktree under $ROOT (run checkout.sh; SHAs must be full 40 hex)" >&2; exit 3; }
case " $PHASES " in *" mergecheck "*) [ "$which" = head ] || { echo "mergecheck needs the PR head (the base has no new constructor)" >&2; exit 5; } ;; esac
git -C "$ROOT/$which" diff --quiet HEAD && git -C "$ROOT/$which" diff --cached --quiet HEAD || { echo "$which worktree is dirty" >&2; exit 6; }
LABEL=$which-${SHA:0:10}-jdk$JDK
OUT=$ROOT/out/$LABEL; WORK=$ROOT/work/$LABEL; M2=$HOME/build-scratch/m2-jvector
[ -e "$OUT" ] && mv "$OUT" "$OUT.prev-$(date +%Y%m%d-%H%M%S)"
[ -n "$ROOT" ] && [ -d "$WORK" ] && rm -rf -- "$WORK"
mkdir -p "$OUT" "$WORK" "$M2"
echo "$(date -Is) $LABEL cpus=$CPUS phases=$PHASES profile=$PROFILE mem=${MEM_GB}g"
rc=0
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m "${MEM_GB}g" --memory-swap "${MEM_GB}g" \
  -e HOME=/work/home -e PHASES="$PHASES" -e PROFILE="$PROFILE" -e PHASE_TIMEOUT="$PHASE_TIMEOUT" \
  -e JAVA_TOOL_OPTIONS="-Xmx1536m -Djava.io.tmpdir=/work/tmp" \
  -e MC_NA -e MC_NB -e MC_DIM -e MC_DEL -e MC_Q -e MC_K -e MC_SEED -e MC_M -e MC_BEAM -e MC_HIER -e MC_EFS \
  -v "$ROOT/$which:/src:ro" -v "$H:/study:ro" -v "$WORK:/work" -v "$OUT:/out" -v "$M2:/m2" -w /work \
  "maven:3.9-eclipse-temurin-$JDK" bash /study/container_build.sh || rc=$?
echo "container rc=$rc"
bash "$H/summarize.sh" "$OUT" | tee "$OUT/summary.txt"
exit "$rc"
