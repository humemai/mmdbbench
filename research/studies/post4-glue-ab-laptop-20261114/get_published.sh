#!/usr/bin/env bash
# REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished.
# get_published.sh VERSION: the RELEASE CANARY (README amendment 7, the #401 gate): download the PUBLISHED native wheel `arcadedb` VERSION from PyPI (sha256 checked against the PyPI JSON) and write cand/published-VERSION.env (native only, unit n_g_l1) so that
#   GLUE_CAND=published-VERSION GLUE_CANARY_ONLY=1 bash run_ab.sh
# measures it as arm B against A = the CI-built post3 wheel (the native A of amendment 6). A published wheel is another build draw (PyPI rebuilds the tag). Downloads from PyPI only; starts no benchmark.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); V=${1:?version, for example 26.11.1.post4}; D=$HOME/build-scratch/post4-published/native/$V
mkdir -p "$D"
line=$(curl -sf "https://pypi.org/pypi/arcadedb/$V/json" | uv run --no-project --python 3.12 python -I -c "
import json,sys
d=json.load(sys.stdin)
u=[x for x in d['urls'] if x['filename'].endswith('manylinux_2_28_x86_64.whl')]
assert len(u)==1, u
print(u[0]['url'], u[0]['digests']['sha256'], u[0]['filename'])")
url=${line%% *}; rest=${line#* }; sha=${rest%% *}; fn=${rest#* }
curl -sf -o "$D/$fn" "$url"
got=$(sha256sum "$D/$fn" | cut -d' ' -f1)
[ "$got" = "$sha" ] || { echo "get_published.sh: SHA MISMATCH $fn $got $sha" >&2; exit 3; }
mkdir -p "$H/cand"
{ echo "# written by get_published.sh: the PUBLISHED arcadedb $V (PyPI), sha256 checked against the PyPI JSON"
  echo "GLUE_B_NATIVE_WHL=$D/$fn"; echo "GLUE_B_NATIVE_SHA256=$sha"; echo "GLUE_B_COMMIT=\"PyPI arcadedb $V\""; echo "GLUE_B_CI_RUNS=\"https://pypi.org/project/arcadedb/$V/\""
  echo 'BACKENDS="native"'; echo 'GLUE_CAND_PRS=""'; echo 'UNITS="n_g_l1:ABZ"'; } > "$H/cand/published-$V.env"
echo "wrote $H/cand/published-$V.env ($fn, sha256 $sha); run: GLUE_CAND=published-$V GLUE_CANARY_ONLY=1 bash run_ab.sh"
