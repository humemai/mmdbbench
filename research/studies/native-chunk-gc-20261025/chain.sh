#!/usr/bin/env bash
# REMOVE WHEN: the native-chunk-gc study (README in this folder) is finished.
# chain.sh: the whole study, UNTIMED. Start it ONLY through quiet_build:  NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=8-13 bash ../../tools/quiet_build.sh ./chain.sh
# 60 runs = (native, jvm) x (docs: 1000 5000 10000 20000 100000; graph: 1000 5000 20000 100000 def) x 3 reps, in an order shuffled per rep (seed 20261025, written to order.tsv), dealt round-robin to 3 lanes
# on cores 8,9 / 10,11 / 12,13 (cores 6,7 belong to the timed queue). A failed run is repeated once at the end. Then report.py writes runs.tsv, results.md and the README results block.
set -u
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1; X=$H/../native-xms-ab-laptop-20261023; . "$X/env.sh"
[ "$(sha256sum "$WHEEL" | cut -d' ' -f1)" = "$WANT_SHA" ] || { echo "wheel hash differs: stop"; exit 1; }
[ -d "$NAT/arcadedb_native" ] || { mkdir -p "$NAT"; unzip -q -o "$WHEEL" -d "$NAT" || exit 1; }
[ -s order.tsv ] || python3 -I - > order.tsv <<'PY'
import random
rng = random.Random(20261025); sizes = {"docs": ["1000", "5000", "10000", "20000", "100000"], "graph": ["1000", "5000", "20000", "100000", "def"]}
arms = [(be, wl, ch) for be in ("native", "jvm") for wl in ("docs", "graph") for ch in sizes[wl]]; i = 0
for rep in (1, 2, 3):
    a = arms[:]; rng.shuffle(a)
    for be, wl, ch in a: print(f"{i % 3}\t{be}\t{wl}\t{ch}\t{rep}"); i += 1
PY
jv=$(UV_OFFLINE=1 uv run --no-project --python 3.12 --with numpy==2.5.0 --with JPype1==1.7.1 --with "$JVM_PKG" python -I -c "import importlib.metadata as m; print(m.version('arcadedb-embedded'), m.version('JPype1'))" 2>&1 | tail -1)
{ echo "started $(date '+%F %T %Z')"; echo "native wheel $WHEEL"; echo "native wheel sha256 $WANT_SHA (verified)"; echo "JVM wheel $JVM_PKG -> $jv"; echo "python $($PY -V 2>&1) numpy $($PY -c 'import numpy; print(numpy.__version__)')"
  echo "kernel $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; echo "MemTotal $(awk '/MemTotal/{print $2}' /proc/meminfo) kB; load at start $(cut -d' ' -f1-3 /proc/loadavg)"
  echo "native isolate args: -Xmx80%RAM -XX:+PrintGC -XX:+VerboseGC; JVM args: -Xmx50%RAM -Xms RAM/64 -Xlog:gc (the laptop defaults as explicit flags, see run_one.sh)"; echo "lanes: 0 = cores 8,9; 1 = 10,11; 2 = 12,13"; } > run-info.txt
lane() { local l=$1 c=$2; while IFS=$'\t' read -r ln be wl ch rep; do [ "$ln" = "$l" ] || continue
  [ -e "raw/$be.$wl.$ch.r$rep.meta" ] && grep -q '"ok":true' "raw/$be.$wl.$ch.r$rep.meta" && continue; echo "$(date +%T) lane $l: $be $wl $ch r$rep"; ./run_one.sh "$be" "$wl" "$ch" "$rep" "$c"; done < order.tsv; }
lane 0 8,9 & lane 1 10,11 & lane 2 12,13 & wait
# one repeat of every run that did not finish clean (empty or failed runs must not pass silently)
while IFS=$'\t' read -r ln be wl ch rep; do m="raw/$be.$wl.$ch.r$rep.meta"; grep -q '"ok":true' "$m" 2> /dev/null && continue; echo "$(date +%T) repeat: $be $wl $ch r$rep"; ./run_one.sh "$be" "$wl" "$ch" "$rep" 8,9; done < order.tsv
echo "finished $(date '+%F %T %Z'); load at end $(cut -d' ' -f1-3 /proc/loadavg)" >> run-info.txt
python3 -I report.py --readme > report.out 2>&1; echo "report rc=$?"
# commit by explicit path in the notes repo (never push); raw logs only when small
N=$(git -C "$H" rev-parse --show-toplevel); P=${H#$N/}; paths=("$P/README.md" "$P/runs.tsv" "$P/results.md" "$P/run-info.txt" "$P/order.tsv" "$P/chunk_probe.py" "$P/run_one.sh" "$P/chain.sh" "$P/report.py" "$P/smoke.sh")
[ "$(du -sk raw | cut -f1)" -lt 8192 ] && for f in raw/*; do paths+=("$P/$f"); done
git -C "$N" add -- "${paths[@]}" && git -C "$N" commit -q -m "native-chunk-gc: 60 untimed runs, results table and generated verdict

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" -- "${paths[@]}"; echo "commit rc=$?"; echo CHAIN-DONE
