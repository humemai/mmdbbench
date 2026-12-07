#!/usr/bin/env bash
# dry_int8.sh: dry run of the TIMED script for the re-pinned build at small N on a plumbing path: prep of sift128-10000 (200 queries) into a private tree (int8-dry-r934c13, NOT the first run's int8-dry), then run_ab_java.sh time with
# NIGHT_DRY=1 (no gates, no claims), a private lock, cores 14,15 (never 6,7), 1 round, short JMH. Checks that both arms are timed, ab.txt is written and ALLDONE is printed, AND (new, CORES.md "Releasing a timed study") that every java
# process of the dry run loaded jvector from the 934c13a build: class-load logs (L1CLASSLOG) name jvector-int8-934c13a and never jvector-int8-575dcee or jvector-4.0.1, and arms.txt carries the new jar's sha256 and not the old one's.
# Three arms (A jv-FP32, B jv-INT8, Z jv-FP32-aa, the A/A arm): the dry run also requires Z's timed files, and that the JMH logs of A, B and Z each name the same jvector jar (INFO QueryBench jvector_jar=...), whose sha256 is the build's: Z's jar sha equals A's.
# Writes dry.OK (its second line 'Z-identity ok jar <sha256>' is what release_int8.sh reads) and calls release_int8.sh. No number of it is kept or cited. Copy of ../java-layer/dry_int8.sh. Run by tools/measure_queue.sh (MEASURE 0, cores 14,15). REMOVE WHEN: the INT8 timed lines are DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); D=${DRY_DIR:-$HOME/build-scratch/int8-dry-r934c13}; CELL=sift128-10000
. "$H/env.sh"
[ -e "$H/build-r934c13.OK" ] || { echo "dry: no build-r934c13.OK" >&2; exit 1; }
rm -f "$H/dry.OK"; rm -rf "${D:?}"; mkdir -p "$D"
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g L1CLASSLOG=$D/cl
bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1 || { echo "dry: prep failed (see $D/prep.out)" >&2; exit 1; }
NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 METRICS="lat qps1 qpsN" JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" \
  bash "$H/run_ab_java.sh" time "$CELL" > "$D/time.out" 2>&1; rc=$?
zid() {   # Z-identity: A, B and Z ran on one jar, the build's; prints the sha256 or nothing
  local a b z pa pb pz sa sb sz; a=$A/jv-FP32.lat.0.log; b=$A/jv-INT8.lat.0.log; z=$A/jv-FP32-aa.lat.0.log
  pa=$(sed -n 's/.*jvector_jar=\([^ ]*\) .*/\1/p' "$a" 2> /dev/null | head -1); pb=$(sed -n 's/.*jvector_jar=\([^ ]*\) .*/\1/p' "$b" 2> /dev/null | head -1); pz=$(sed -n 's/.*jvector_jar=\([^ ]*\) .*/\1/p' "$z" 2> /dev/null | head -1)
  [ -n "$pa" ] && [ "$pa" = "$pb" ] && [ "$pa" = "$pz" ] && [ -f "$pa" ] || return 1
  sa=$(sha256sum "$pa" | cut -d' ' -f1); sz=$(sha256sum "$pz" | cut -d' ' -f1); [ "$sa" = "$sz" ] && [ "$sa" = "$NEWSHA" ] && echo "$sa"; }
A=$OUT/$CELL/ab; NEWSHA=$(sha256sum "$INT8_JAR" | cut -d' ' -f1); OLDSHA=80b15e2ce12e16fe690b20e19a024d57bf220bc66ad3ecf17dd60a7f8a79f787
if [ $rc -eq 0 ] && tail -1 "$D/time.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ] && grep -q 'calib jv-INT8' "$A/arms.txt" && grep -q 'calib jv-FP32' "$A/arms.txt" && ls "$A"/jv-INT8.lat.*.json > /dev/null 2>&1 && ls "$A"/jv-FP32.qpsN.*.json > /dev/null 2>&1 \
  && grep -q 'calib jv-FP32-aa' "$A/arms.txt" && ls "$A"/jv-FP32-aa.lat.*.json "$A"/jv-FP32-aa.qpsN.*.json > /dev/null 2>&1 && [ "$(grep -c "^arm .* jvector jar sha256 $NEWSHA" "$A/arms.txt")" = 3 ] && ZID=$(zid) && [ -n "$ZID" ] \
  && grep -q "$NEWSHA" "$A/arms.txt" && ! grep -q "$OLDSHA" "$A/arms.txt" \
  && ls "$D"/cl.*.log > /dev/null 2>&1 && grep -l 'jvector-int8-934c13a' "$D"/cl.*.log > /dev/null 2>&1 && ! grep -l -e 'jvector-int8-575dcee' -e 'jvector-4\.0\.1' "$D"/cl.*.log > /dev/null 2>&1; then
  { date -Is; echo "Z-identity ok jar $ZID"; } > "$H/dry.OK"; echo "$(date -Is) dry run ok ($D/time.out; jar $NEWSHA)"; bash "$H/release_int8.sh"; exit 0
fi
echo "dry run FAILED rc=$rc (see $D/time.out; class logs $D/cl.*.log)" >&2; tail -5 "$D/time.out" >&2; exit 1
