#!/usr/bin/env bash
# Step 3 (2026-10-25): the native arms of this study re-run on the columnar prototype wheel (native-columnar-ab/x/B, +colstr), UNTIMED, two replicates, one fresh process per arm
# (run_all.sh, new c-* arms), then the table is written to colstr_table.md and appended to README.md. Always inside quiet_build, cores 8-13:
#   HEAVY_CPUS=8-13 NEED_GB=11 JOB_MEM_GB=13 bash ../../tools/quiet_build.sh bash colstr_run.sh      (completion marker: COLSTR_DONE in this folder)
set -u; A=$(cd "$(dirname "$0")" && pwd); cd "$A"; rm -f COLSTR_DONE
ARMS="c-rows-mixed-i0 c-rows-mixed-i1 c-cols-mixed-i0 c-cols-mixed-i1 c-json-mixed-i0 c-json-mixed-i1 c-cols-numvec-i1"
for REP in r1 r2; do ARMS="$ARMS" REP=$REP bash ./run_all.sh; done
python3 -I ./colstr_table.py > colstr_table.md
python3 -I - <<'PY'
import re
t = open("colstr_table.md").read(); r = open("README.md").read()
head = "\n## Step 3: the columnar prototype, same arms (untimed, 2026-10-25)\n"
body = head + "`c-rows-*` = `insert_many` of the same dict rows on the prototype wheel (`26.10.2.dev1+colstr`, bindings commit in the PR, library built from `native-spike` at 8a7d4b9f6b, `-march=compatibility`; chunks are transposed to columns and sent by address); `c-cols-*` = one `insert_columns` call with the numpy and `list[str]` columns; `c-json-*` = the same prototype image with `ARCADEDB_NATIVE_BULK=0` (the JSON path, a control for the image itself); `n-*` = the dev1 arms above. `pack` = transpose of dict rows plus the column layout in Python. Same harness, GC options and cores as the arms above; untimed and indicative, no speed claim.\n\n" + t + "\n"
r = re.sub(r"\n## Step 3: the columnar prototype.*?(?=\n## |\Z)", "", r, flags=re.S)
open("README.md", "w").write(r.rstrip("\n") + "\n" + body)
PY
date -Is > COLSTR_DONE
