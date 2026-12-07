#!/usr/bin/env bash
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': arm sets vec A C R O Q Z, wb A C O Z (the loops read env.sh line_arms; only these comments changed).
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. release-x.sh: the SEPARATE release step of the follow-up lines (OUT=vec and OUT=wb); the core line's release-real.sh and its queue line stay as they are and run first (img/READY).
# For each line (vec, wb), independently: prep_x.sh (C pinned, Q checked, IMAGES-X.sha256), the toy dry run on the real per-arm images (dry-x.sh LINE: rounds 0..1, SCALE=20, cores 14,15), dry-gate-x.sh, a check of dry-x-LINE/arms.txt that every arm ran its own image
# directory, that the version string recorded for it names the expected provider and GC (A, C, R, Z: GraalVM CE 25.4.4.1.1, serial gc; O, Q: Oracle GraalVM 25.0.4, serial gc), that A and Z are one binary and every other arm a different one (so C != A);
# only then img/READY.LINE is written and the line's skip marker (laptop-night-queue-20261022/skip/oracle-graalvm-eval-laptop-20261101@LINE) is removed. A failure of one line removes its READY.LINE and keeps its marker; the other line is still tried.
# Q (Vector API image, vec only) that FAILS its toy dry run (no CHECK ok, a crash or the 900 s hang guard) is dropped (img/Q/SKIP): img/Q/SKIP gets the reason and the dry run is repeated without it. A Q that passes but is slow is KEPT: its toy-size run time against A is printed ("Q/A toy-size process time") for the decision.
# Queue (MEASURE 1, NEED_GB 4, JOB_MEM_GB 6, cores 14,15): cd <this folder> && bash release-x.sh > release-x.log 2>&1   (worst case about 1 h: Q can hit the 900 s guard on several toy runs)
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
[ -e "$IMG/READY" ] || { echo "release-x: $IMG/READY missing: run release-real.sh first"; exit 1; }
bash "$H/prep_x.sh" > "$H/prep-x.log" 2>&1 || { echo "release-x: prep_x.sh failed (prep-x.log)"; exit 1; }
RC=0
one() { # one LINE
  # 2026-11-02 fix: one local statement expands all its words before assigning, so $L in SK= and R= was unbound (set -u killed the script there).
  local L=$1; local SK=$H/../laptop-night-queue-20261022/skip/oracle-graalvm-eval-laptop-20261101@$(line_out "$L") R=$H/dry-x-$L a n line v ver tt ta
  undo() { rm -f "$IMG/READY.$L"; echo "release-x $L: $1; img/READY.$L removed, skip marker kept"; RC=1; return 1; }
  rm -f "$IMG/READY.$L"; [ -e "$SK" ] || echo "release-x $L: note: no skip marker $SK (already released or never armed)"
  for pass in 1 2; do
    rm -rf "$R"; bash "$H/dry-x.sh" "$L" > "$H/dry-x-$L.log" 2>&1; rcd=$?; arms=$(line_arms "$L")
    if [ $rcd = 0 ] && bash "$H/dry-gate-x.sh" "dry-x-$L/ab" "$arms" > "$H/dry-gate-x-$L.log" 2>&1; then
      # 2026-11-01 (parent review): a Q that passes but is far slower than A would cost hours per timed round at 100k vectors (CE master with the
      # Vector API was 433x slower at compat in vectorapi-native): Q stays in the timed line only if every toy unit has Q/A <= Q_MAX_RATIO (default 5);
      # else its toy-size times are the (untimed) finding, img/Q/SKIP records them, and the dry run is repeated without Q.
      if [ $pass = 1 ] && [ "$L" = vec ] && printf '%s' "$arms" | grep -q Q && slow=$(q_too_slow "$R"); then
        echo "Q passed its toy dry run but is too slow for the timed line (limit Q/A <= ${Q_MAX_RATIO:-5}x; $slow): dropped, repeating the dry run without Q" | tee "$IMG/Q/SKIP"; continue
      fi
      break
    fi
    if [ $pass = 1 ] && [ "$L" = vec ] && printf '%s' "$arms" | grep -q Q && ! { [ -s "$R/ab/vec128.Q.0.txt" ] && grep -a -q '^CHECK ok' "$R/ab/vec128.Q.0.txt"; } && ls "$R"/ab/*.A.0.txt > /dev/null 2>&1; then
      echo "Q failed its toy-size dry run (rc $rcd; see $R/ab/*.Q.*.txt, dry-x-$L.log): dropped, repeating the dry run without Q" | tee "$IMG/Q/SKIP"; continue
    fi
    undo "dry run or gate failed on the real images (dry-x-$L.log, dry-gate-x-$L.log: $(cat "$H/dry-gate-x-$L.log" 2> /dev/null | head -1))"; return 1
  done
  n=0; arms=$(line_arms "$L")
  for a in $(echo "$arms" | grep -o .); do
    n=$((n + 1)); line=$(grep "^  $a  $IMG/$a " "$R/arms.txt") || { undo "arm $a did not run $IMG/$a (dry-x-$L/arms.txt)"; return 1; }
    IFS='|' read -r want_prov want_gc <<< "$(arm_expect "$a")"; ver=$(printf '%s' "$line" | sed -n 's/.*  ver \(.*\)  [0-9a-f]\{64\}$/\1/p')
    printf '%s' "$ver" | grep -q -F "$want_prov" && printf '%s' "$ver" | grep -qi -F "$want_gc" || { undo "arm $a: version string '$ver' in the arms record does not show '$want_prov' / '$want_gc'"; return 1; }
  done
  [ "$(grep -E '^  [A-Z]  ' "$R/arms.txt" | awk '{print $NF}' | sort -u | wc -l)" = "$((n - 1))" ] || { undo "expected $((n - 1)) distinct image sha256 in dry-x-$L/arms.txt (A and Z identical, every other arm different, C != A)"; return 1; }
  [ "$(grep -E '^  [AZ]  ' "$R/arms.txt" | awk '{print $NF}' | sort -u | wc -l)" = 1 ] || { undo "A and Z are not the same binary"; return 1; }
  if printf '%s' "$arms" | grep -q Q; then   # information for the user: how slow is the Vector API image at toy size (process wall, t1 - t0 of the .meta files)
    for u in $(cat "$R/units.txt"); do
      tt=$($PYI -c "import json,sys; m=json.load(open(sys.argv[1])); print('%.1f' % (m['t1']-m['t0']))" "$R/ab/$u.Q.1.meta" 2> /dev/null); ta=$($PYI -c "import json,sys; m=json.load(open(sys.argv[1])); print('%.1f' % (m['t1']-m['t0']))" "$R/ab/$u.A.1.meta" 2> /dev/null)
      echo "release-x $L: Q/A toy-size process time $u: Q ${tt}s, A ${ta}s"
    done
  fi
  touch "$IMG/READY.$L"; rm -f "$SK" && echo "release-x $L: images pinned, dry run on the real images passed (arms $arms), img/READY.$L written, skip marker removed"
}
q_too_slow() {   # q_too_slow DRYDIR: prints "unit Q/A ratio" for every toy unit above Q_MAX_RATIO and returns 0 when any is; returns 1 when all are within it
  local R=$1 u tq ta out="" lim=${Q_MAX_RATIO:-5}
  for u in $(cat "$R/units.txt"); do
    tq=$($PYI -c "import json,sys; m=json.load(open(sys.argv[1])); print(m['t1']-m['t0'])" "$R/ab/$u.Q.1.meta" 2> /dev/null) || continue
    ta=$($PYI -c "import json,sys; m=json.load(open(sys.argv[1])); print(m['t1']-m['t0'])" "$R/ab/$u.A.1.meta" 2> /dev/null) || continue
    $PYI -c "import sys; sys.exit(0 if float(sys.argv[1]) > float(sys.argv[3]) * float(sys.argv[2]) else 1)" "$tq" "$ta" "$lim" && out="$out $u Q ${tq%.*}s/A ${ta%.*}s;"
  done
  [ -n "$out" ] && { printf '%s' "$out"; return 0; }; return 1
}
one vec; one wb
exit $RC
