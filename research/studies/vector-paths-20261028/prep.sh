#!/usr/bin/env bash
# REMOVE WHEN: the vector-paths-20261028 study is reported or dropped. prep.sh [N [NQ]]: UNTIMED. Compile PathsBench.java (javac inside the JDK 25 container, classes to $CLS) and build the prebuilt database + exact truth
# (PathsBench prep): $PREP/db, truth.bin, prep.txt, db.pins. Never on the timed cores 6,7 (refused). Cores: PREP_CPUS (default 4,5). Refuses when $PREP/prep.txt exists (a finished prep is never rebuilt: set FORCE_PREP=1 only
# for a PREP directory you created for a smoke). N default 100000, NQ default 1000. Env: see env.sh (BASE, PREP, CLS, DATA, JARS).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; N=${1:-100000}; NQP=${2:-1000}; PC=${PREP_CPUS:-4,5}
case $PC in 6,7|6|7) echo "prep.sh: never on the timed cores 6,7" >&2; exit 4;; esac
[ -d "$JARS" ] && [ -f "$DATA/base.npy" ] && [ -f "$DATA/q.npy" ] && [ -f "$DATA/meta.json" ] || { echo "prep.sh: jars $JARS or data $DATA missing" >&2; exit 1; }
if [ -s "$PREP/prep.txt" ]; then
  [ "${FORCE_PREP:-}" = 1 ] && [ -n "$PREP" ] && [ "$PREP" != / ] && rm -rf "${PREP:?}" || { echo "prep.sh: $PREP is already prepared (prep.txt exists): not rebuilding" >&2; exit 1; }
fi
mkdir -p "$PREP" "$CLS" || exit 1
docker run --rm --cpuset-cpus "$PC" -m 6g --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$JARS:/jars:ro" -v "$DATA:/data:ro" -v "$PREP:/prep" -v "$CLS:/cls" -v "$H:/src:ro" "$IMG" \
  bash -c "set -e; javac -cp '/jars/*' -d /cls /src/PathsBench.java && java -Xmx4g -XX:+UseCompactObjectHeaders -cp '/jars/*:/cls' PathsBench prep /prep /data $N $NQP" 2>&1 | tr '\r' '\n' | grep -a -E '^(INFO|PREP|CHECK|Exception|[A-Za-z.]*(Error|Exception)|\sat )' | cut -c1-600
rc=${PIPESTATUS[0]}
[ "$rc" = 0 ] && [ -s "$PREP/prep.txt" ] && [ -s "$PREP/truth.bin" ] && [ -s "$PREP/db.pins" ] || { echo "prep.sh: failed (rc $rc)" >&2; exit 1; }
( cd "$CLS" && sha256sum PathsBench*.class ) > "$PREP/classes.sha256"; sha256sum "$DATA/q.npy" "$DATA/base.npy" > "$PREP/data.sha256"
echo "PREP DONE $PREP n $N nq $NQP"
