#!/usr/bin/env bash
# prep.sh [CPUS1 CPUS2 CPUS3]: untimed. Fills the uv cache (network, once), writes queries + exact ground truth, builds the three databases (one per lane, in parallel, no memory cap, heap 4g),
# prints the file sizes and the cap start value. Resumable: a database with .built is kept. Output: $SC/db/ARM/db, $SC/data-N/.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
L=(${1:-2,4} ${2:-6,8} ${3:-12,13}); mkdir -p "$SC/db" "$RES"
[ -s "$QDIR/gt.npy" ] || ${HELPERS:+taskset -c $HELPERS} "$H/py.sh" prep_data.py --data "$DATA" --n "$N" --nq "$NQ" --warm "$WARM" --out "$QDIR" || exit 1
i=0; pids=()
for arm in $DBARMS; do
  if [ ! -e "$SC/db/$arm/.built" ]; then
    ( rm -rf "$SC/db/$arm"; mkdir -p "$SC/db/$arm"
      BENCH_HEAP=${BUILD_HEAP:-4g} taskset -c "${L[$i]}" "$H/py.sh" build_index.py --arm "$arm" --n "$N" --data "$DATA" --out "$SC/db/$arm/db" --q "$QDIR" > "$SC/db/$arm/build.log" 2>&1 \
        && grep -q '^BUILD ok' "$SC/db/$arm/build.log" && touch "$SC/db/$arm/.built" ) & pids+=($!)
  fi
  i=$((i + 1))
done
for p in "${pids[@]:-}"; do [ -n "$p" ] && wait "$p"; done
for arm in $DBARMS; do [ -e "$SC/db/$arm/.built" ] || { echo "prep: build of $arm FAILED, see $SC/db/$arm/build.log"; exit 1; }; done
python3 -I "$H/sizes.py" "$SC/db" "${OUT_HEAP_MB:-1024}" | tee "$RES/sizes.txt"
grep -h '^INFO built' "$SC"/db/*/build.log | cut -c1-300
