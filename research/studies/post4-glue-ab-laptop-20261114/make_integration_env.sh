#!/usr/bin/env bash
# REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished.
# make_integration_env.sh VERSION NATIVE_WHL JVM_WHL COMMIT "RUN_URL_NATIVE RUN_URL_JVM" (README amendment 10): the INTEGRATION GATE selector. Writes cand/integration-VERSION.pair (the six B lines of env.sh: wheel paths, their sha256 computed here,
# the commit, the CI runs) and cand/integration-VERSION.env (what `GLUE_CAND=integration-VERSION bash run_ab.sh` sources: the pair, BACKENDS "native jvm", GLUE_CAND_PRS empty = the whole integration, UNITS = UNITS_ALL: every
# unit of figures.tsv, the union of all PR figures and the cell-shape guards, arms ABZ). Swapping the wheel pair (v2 -> v3) is this script with the new VERSION and the new wheels, then the one token integration-v2 -> integration-v3 (and OUT=gate-v2 -> gate-v3)
# in the queue line. It refuses to overwrite an existing VERSION and never starts a run. The engine identity guard is printed, run it as prep.sh does.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); V=${1:?VERSION, for example v2}; NW=${2:?native wheel}; JW=${3:?jvm wheel}; C=${4:?commit (40 hex)}; R=${5:?run urls}
[ -f "$NW" ] && [ -f "$JW" ] || { echo "make_integration_env.sh: a wheel is missing" >&2; exit 4; }
[ "${#C}" = 40 ] || { echo "make_integration_env.sh: the commit must be the full 40 hex sha" >&2; exit 4; }
[ ! -e "$H/cand/integration-$V.env" ] && [ ! -e "$H/cand/integration-$V.pair" ] || { echo "make_integration_env.sh: cand/integration-$V.* exists already" >&2; exit 4; }
mkdir -p "$H/cand"
{ echo "# the B pair of the integration gate run $V (README amendment 10), written by make_integration_env.sh"; echo
  echo "GLUE_B_NATIVE_WHL=$NW"; echo "GLUE_B_NATIVE_SHA256=$(sha256sum "$NW" | cut -d' ' -f1)"
  echo "GLUE_B_JVM_WHL=$JW"; echo "GLUE_B_JVM_SHA256=$(sha256sum "$JW" | cut -d' ' -f1)"
  echo "GLUE_B_COMMIT=$C"; echo "GLUE_B_CI_RUNS=\"$R\""; } > "$H/cand/integration-$V.pair"
cat > "$H/cand/integration-$V.env" << EOT
# the INTEGRATION GATE selector $V (README amendment 10): every unit, both backends, the whole integration (GLUE_CAND_PRS empty), the B pair of integration-$V.pair.
. "\$H_ENV/cand/integration-$V.pair"
BACKENDS="native jvm"
GLUE_CAND_PRS=""
UNITS=\$UNITS_ALL
EOT
cat "$H/cand/integration-$V.pair"; echo ---; cat "$H/cand/integration-$V.env"
echo "identity guard (native, jvm): GLUE_CAND=integration-$V bash -c '. $H/env.sh; for be in native jvm; do A=WHL_A_\$be; B=GLUE_B_\${be^^}_WHL; uv run --no-project python -I $H/../../tools/post1_identity_check.py \"\${!A}\" \"\${!B}\"; done'"
