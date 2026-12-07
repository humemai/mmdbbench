#!/usr/bin/env bash
# captune.sh CPUS: choose OUT_CAP (untimed). Rule fixed before any timed run (README 'Cap derivation'). Needs calib/settings-IN.json.
# Ladder of caps (MiB, ascending; sizes.py writes it: start = heap + 500 + 1.5 x PQ hot set, rounded up to 256; start-256 ... start+2048). For each cap one run of PRODUCT at the target-0.95 setting (OUT heap):
#   OK if rc 0, no oom_kill, and p50 <= 1.25 x its IN p50. The first OK cap is the OUT cap. Then NONE and FUSED are probed at it:
#   BINDING if NONE p50 >= 1.5 x its IN p50 (fp32 is starved, PQ is not). Otherwise OUT_STATUS=NOT-BINDING and the OUT regime makes no claim.
# Writes caps.env (OUT_CAP, OUT_STATUS) and captune.txt. LADDER="1536 1792 ..." overrides (smoke).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
CPUS=$1; T=${CT_TARGET:-0.95}; P=$RES/captune; mkdir -p "$P"; LADDER=${LADDER:-$(cat "$SC/db/ladder.txt")}
p50() { grep -a -m1 'RESULT p50_ms' "$1.txt" 2>/dev/null | awk '{print $3}'; }
oom() { grep -a -o 'oom_kill=[0-9]*' "$1.txt" 2>/dev/null | head -1 | cut -d= -f2; }
probe() { LANEID=captune SETTINGS_FROM=IN CAP=$1 "$H/run_one.sh" OUT "$CPUS" "$2" "$T" "$P/$2.cap$1" >/dev/null; }
for arm in NONE PRODUCT FUSED; do LANEID=captune SETTINGS_FROM=IN "$H/run_one.sh" IN "$CPUS" "$arm" "$T" "$P/$arm.IN" > /dev/null; done
ref_pq=$(p50 "$P/PRODUCT.IN"); ref_none=$(p50 "$P/NONE.IN"); chosen=; : > "$P/../captune.txt"
echo "IN reference p50 ms (target $T): NONE $ref_none PRODUCT $ref_pq FUSED $(p50 "$P/FUSED.IN")" | tee -a "$RES/captune.txt"
for cap in $LADDER; do
  probe "${cap}m" PRODUCT; v=$(p50 "$P/PRODUCT.cap${cap}m"); o=$(oom "$P/PRODUCT.cap${cap}m")
  ok=$(python3 -I -c 'import sys; v,r,o=sys.argv[1:4]; print(int(bool(v) and float(v)<=1.25*float(r) and o in ("0","")))' "${v:-0}" "${ref_pq:-1}" "${o:-}")
  echo "cap ${cap}m PRODUCT p50 ${v:-none} (limit $(python3 -I -c "print(round(1.25*float('${ref_pq:-0}'),3))")) oom_kill ${o:-?} -> $([ "$ok" = 1 ] && echo OK || echo no)" | tee -a "$RES/captune.txt"
  [ "$ok" = 1 ] && { chosen=${cap}m; break; }
done
status=NOT-BINDING
if [ -n "$chosen" ]; then
  probe "$chosen" NONE; probe "$chosen" FUSED; vn=$(p50 "$P/NONE.cap$chosen"); vf=$(p50 "$P/FUSED.cap$chosen")
  b=$(python3 -I -c 'import sys; v,r=sys.argv[1:3]; print(int(bool(v) and float(v)>=1.5*float(r)))' "${vn:-0}" "${ref_none:-1}")
  [ "$b" = 1 ] && status=BINDING
  echo "at $chosen: NONE p50 ${vn:-none} (IN $ref_none, need >= 1.5x), FUSED p50 ${vf:-none} -> $status" | tee -a "$RES/captune.txt"
else echo "no cap of the ladder keeps PRODUCT within 1.25x of IN: OUT regime NOT-BINDING / not reachable" | tee -a "$RES/captune.txt"; chosen=${LADDER##* }m; fi
printf 'OUT_CAP=%s\nOUT_STATUS=%s\n' "$chosen" "$status" > "$RES/caps.env"; cat "$RES/caps.env"
