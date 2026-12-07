# env.sh: sourced by every script of this folder (bash). Derived from pq-speed-20261022/env.sh (same harness, more arms). mini if ~/ab-2610/conf/env.sh exists, else laptop (smoke only).
# Arms: A = NONE; B = INT8, BINARY, PQ10 (PRODUCT, default rerankOversample 10), PQ30 (PRODUCT database, rerank 30). FUSED (fusedPQ true) is probed untimed only (size, memory, recall): the SQL path does not read its fused codes (pq-speed README).
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
N=${N:-1000000}; NQ=${NQ:-1000}; WARM=${WARM:-3000}
ARMS=${ARMS:-"NONE INT8 BINARY PQ10 PQ30"}          # timed arms (round-robin order in lane.sh)
MEMARMS=${MEMARMS:-"NONE ENC8 INT8 BINARY PQ10 PQ30 FUSED"}   # untimed probes (memory, disk, recall)
ARMS_T12=${ARMS_T12:-"$ARMS ENC8"}   # ENC8 (encoding=INT8, byte property: the one existing disk saver) is timed in the 0.95 tiers only
DBARMS="NONE ENC8 INT8 BINARY PRODUCT FUSED"; BARMS=${BARMS:-"NONE INT8 BINARY PRODUCT"}   # databases; arms of the build-time A/B
dbarm() { case $1 in PQ10|PQ30) echo PRODUCT;; *) echo "$1";; esac; }
pq_pre() { :; }; pq_post() { :; }           # lane hooks; mini_job.sh redefines them
NMP=${NMP:-mab-qm}; RUNS=${RUNS:-}
PYIMAGE=${PYIMAGE:-eclipse-temurin:25-jdk}
IN_CAP=${IN_CAP:-12g}; IN_HEAP=${IN_HEAP:-4g}; OUT_HEAP=${OUT_HEAP:-1g}; export BN=${BN:-25000}
export UV_PYTHON_PREFERENCE=only-managed
if [ -e "$HOME/ab-2610/conf/env.sh" ]; then
  MACH=mini; . "$HOME/ab-2610/conf/env.sh"
  DATA=${DATA:-$AB/data/dense1m}; SC=${SC:-$AB/scratch/quant-matrix}; SRC=${SRC:-$AB/scratch/pq-speed}; RES=${RES:-$AB/out/quant-matrix-20261023}
  WHEEL=${WHEEL:-$(cat "$AB/conf/wheel-pq-sync" 2>/dev/null)}
  QG=$AB/tools/quiet_gate.py; HELPERS=${HELPERS:-16-19}; ABPY=$AB/tools/ab.py
  if [ -n "${PQ_JOB:-}" ]; then . "$HERE/mini_job.sh"; RES=$OUT; NMP=mab-qm; RUNS=$AB/scratch/quant-matrix-run; fi
  # the OUT cap is the one captune.sh of pq-speed chose (same container machinery); without it: the derivation's start value (heap 1024 + 500 + 1.5 x PQ hot set = 1792 MiB)
  [ -s "$AB/out/pq-speed-out-20261022/caps.env" ] && . "$AB/out/pq-speed-out-20261022/caps.env"
  OUT_CAP=${OUT_CAP:-1792m}
else
  MACH=laptop; DATA=${DATA:-$HOME/bench-data/dense1m}; SC=${SC:-$HOME/build-scratch/quant-matrix}; SRC=$SC; RES=${RES:-$SC/out}; OUT_CAP=${OUT_CAP:-1792m}
  WHEEL=${WHEEL:-$(ls $BUILD_SCRATCH/sync-7f65a6e642/arcadedb_embedded-*.whl 2>/dev/null | head -1)}
  QG=; HELPERS=${HELPERS:-}; ABPY=$HERE/../../tools/ab.py
fi
RUNS=${RUNS:-$SC}; QDIR=$SC/data-$N
TEMPZ=; for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type" 2>/dev/null)" = x86_pkg_temp ] && TEMPZ=$z; done
temp() { if [ -n "$TEMPZ" ]; then echo $(( $(cat "$TEMPZ/temp") / 1000 )); else echo 0; fi; }
thr() { local s=0 c; for c in ${1//,/ }; do s=$(( s + $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms 2>/dev/null || echo 0) )); done; echo $s; }
