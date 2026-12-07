#!/usr/bin/env bash
# answer_check.sh ODIR: the ANSWER CHECK of the pr11319 study (README "Answer check"). For arm ad-BINARY (ef 20, rerank 10) and ad-NONE (ef 50, rerank 0), at the pre-registered settings, on the prepared database of CELL:
# engine A (base jar), engine B (PR head jar) and engine Z (base jar again) each answer EVERY query (vq.AnswerCheck, nq queries) once, untimed; the files hold the top-10 ids and the raw float bits of the distances.
# PASS = for each arm: three files of nq lines, ONE sha256 digest across A, B and Z (exact: the in-place read returns the same floats and the same cosine is computed; no tolerance), HAS_StoredVectorReader false for A and Z
# and true for B, and the ENGINE_JAR of each run is the jar meant. Writes ODIR/answer-check.OK (the digests) or ODIR/answer-check.FAIL (the reasons); exit 0 / 1. A mismatch is itself a finding about the PR (answers
# changed) and is reported apart from the timing. Env: CELL CPUS (6,7) HEAP NQ; the caller holds the timed lock (night_take) when CPUS is 6,7. Not resumable (about 2 to 3 minutes).
set -u; H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; O=${1:?ODIR}; CELL=${CELL:?}; CPUS=${CPUS:-6,7}; HEAP=${HEAP:-5g}; NQ=${NQ:-1000}; D=$DATA/$CELL; W=$WORK/$CELL
mkdir -p "$O/answers"; rm -f "$O/answer-check.OK" "$O/answer-check.FAIL"; fail=; ok="answer check $(date -Is) cell $CELL nq $NQ"
for arm in ad-BINARY ad-NONE; do
  read -r ef rr <<< "$(arm_set "$arm")"; dig=
  for eng in A B Z; do
    case $eng in B) ej=$ENGINE_B;; *) ej=$ENGINE_A;; esac; f=$O/answers/$arm.$eng
    taskset -c "$CPUS" nice -n 10 java -Xmx$HEAP "${JFLAGS[@]}" -cp "$(cp_for "$ej")" vq.AnswerCheck --arm "$arm" --dir "$D" --work "$W" --nq "$NQ" --ef "$ef" --rerank "$rr" --out "$f.txt" > "$f.log" 2>&1
    # The markers are read anywhere on a line: an engine log line without its newline can precede one (dry run 2026-11-05: "...(6 pages)DIGEST ...").
    rc=$?; dl=$(grep -oE 'DIGEST [0-9a-f]{64} lines=[0-9]+' "$f.log" | tail -n 1); d=$(printf '%s' "$dl" | cut -d' ' -f2); n=${dl##*lines=}
    if [ $rc -ne 0 ] || [ -z "$d" ] || ! grep -qE 'ANSWERCHECK ok arm=' "$f.log"; then fail="$fail; $arm $eng: run failed rc=$rc digest=${d:-none} (see $f.log)"; continue; fi
    [ "$n" = "$NQ" ] || fail="$fail; $arm $eng: $n lines, expected $NQ"
    want=false; [ "$eng" = B ] && want=true; [ "$(grep -oE 'HAS_StoredVectorReader (true|false)' "$f.log" | sort -u)" = "HAS_StoredVectorReader $want" ] || fail="$fail; $arm $eng: HAS_StoredVectorReader is not $want (wrong engine jar on the classpath)"
    grep -qF "ENGINE_JAR $ej" "$f.log" || fail="$fail; $arm $eng: ENGINE_JAR is not $ej"
    [ -n "$dig" ] || dig=$d; [ "$d" = "$dig" ] || fail="$fail; $arm $eng: digest $d differs from $dig (the answers of the engines differ)"
    ok="$ok; $arm $eng digest $d lines $n"
  done
done
if [ -z "$fail" ]; then echo "$ok" > "$O/answer-check.OK"; cat "$O/answer-check.OK"; exit 0; fi
echo "answer check FAILED$fail" | tee "$O/answer-check.FAIL" >&2; exit 1
