# env.sh: sourced by every script of this folder (bash). mini if ~/ab-2610/conf/env.sh exists, else laptop (smoke only).
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
N=${N:-1000000}; NQ=${NQ:-1000}; WARM=${WARM:-3000}
ARMS=${ARMS:-"NONE PRODUCT FUSED"}          # PQTUNED (PRODUCT db, cheapest (ef, rerank)) is optional: ARMS="NONE PRODUCT FUSED PQTUNED"
DBARMS="${DBARMS:-NONE PRODUCT FUSED}"                 # arms that need their own database
PYIMAGE=${PYIMAGE:-eclipse-temurin:25-jdk}  # already on mini and laptop (other studies); only provides glibc, python comes from uv (managed), the JRE from the wheel
IN_CAP=${IN_CAP:-12g}; IN_HEAP=${IN_HEAP:-4g}; OUT_HEAP=${OUT_HEAP:-1g}
export UV_PYTHON_PREFERENCE=only-managed    # the same interpreter on the host (prep) and in the container (no system python there)
if [ -e "$HOME/ab-2610/conf/env.sh" ]; then
  MACH=mini; . "$HOME/ab-2610/conf/env.sh"  # AB, uv on PATH, caches under scratch/
  DATA=${DATA:-$AB/data/dense1m}; SC=${SC:-$AB/scratch/pq-speed}; RES=${RES:-$AB/out/pq-speed-20261022}
  WHEEL=${WHEEL:-$(cat "$AB/conf/wheel-pq-sync" 2>/dev/null)}
  QG=$AB/tools/quiet_gate.py; HELPERS=${HELPERS:-16-19}; ABPY=$AB/tools/ab.py
else
  MACH=laptop; DATA=${DATA:-$HOME/bench-data/dense1m}; SC=${SC:-$HOME/build-scratch/pq-speed}; RES=${RES:-$SC/out}
  WHEEL=${WHEEL:-$(ls $BUILD_SCRATCH/sync-7f65a6e642/arcadedb_embedded-*.whl 2>/dev/null | head -1)}
  QG=; HELPERS=${HELPERS:-}; ABPY=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py   # no quiet_gate on the laptop: the smoke runs under quiet_build.sh, which sets the flag quiet_gate waits on
fi
QDIR=$SC/data-$N
[ -s "$RES/fused-gate.env" ] && . "$RES/fused-gate.env"   # FUSED_GATE=PASS|FAIL from fused_gate.py
[ -s "$RES/caps.env" ] && . "$RES/caps.env"   # OUT_CAP (and OUT_STATUS) written by captune.sh
TEMPZ=; for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type" 2>/dev/null)" = x86_pkg_temp ] && TEMPZ=$z; done
temp() { if [ -n "$TEMPZ" ]; then echo $(( $(cat "$TEMPZ/temp") / 1000 )); else echo 0; fi; }
thr() { local s=0 c; for c in ${1//,/ }; do s=$(( s + $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms 2>/dev/null || echo 0) )); done; echo $s; }
