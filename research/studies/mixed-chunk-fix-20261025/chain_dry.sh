#!/usr/bin/env bash
# Re-points arm B of insert-many-temporal-ab-laptop-20261025 at the JVM PR files (patches/jvm and patches/java are copies of humemai#528's core.py, type_conversion.py, DocumentBatcher.java), re-pins the tree hashes (pin.sh, compiles the bridge class), refreshes SHA256SUMS, then the UNTIMED dry run (dry.sh: prep.sh incl. the stored-value differential, cores 14,15, NIGHT_DRY=1). Markers in this folder: CHAIN_DRY_DONE, CHAIN_DRY_FAILED. Output: out/chain_dry.log and $S/dry/.
S=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/insert-many-temporal-ab-laptop-20261025; M=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/mixed-chunk-fix-20261025; Q=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
cd $S
HEAVY_CPUS=14,15 NEED_GB=4 JOB_MEM_GB=6 bash $Q bash $S/pin.sh > $M/out/pin.log 2>&1 || { touch $M/CHAIN_DRY_FAILED $M/CHAIN_DRY_DONE; exit 1; }
( cd $S && for f in $(awk '{print $2}' SHA256SUMS | grep -v '^/'); do :; done
  python3 -I - <<'PY'
import hashlib, os
p = "SHA256SUMS"; out = []
for line in open(p):
    h, name = line.rstrip("\n").split("  ", 1)
    if not name.startswith("/") and os.path.exists(name):
        h = hashlib.sha256(open(name, "rb").read()).hexdigest()
    out.append(f"{h}  {name}\n")
open(p, "w").writelines(out)
PY
)
HEAVY_CPUS=14,15 NEED_GB=4 JOB_MEM_GB=6 bash $Q bash $S/dry.sh > $M/out/chain_dry.log 2>&1 && touch $M/CHAIN_DRY_DONE || touch $M/CHAIN_DRY_FAILED
