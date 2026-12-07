#!/usr/bin/env bash
# Smallest-scale smoke of the PR 11521 pre-verification, the first compile of DdlFloor.java and CrashProbe.java (the laptop guard keeps
# javac out of a session shell). On success it writes $W/smoke.OK, which run.sh and crash_probe.sh insist on.
#   1. compile both classes against the base jars
#   2. DdlFloor, 1 repetition of perstmt and reopen, both arms, both JDKs: at least 20 STMT lines, no ERR
#   3. one strace run (head, JDK 25) with -ttt and --mark: summarize.py smoke checks that the MARK join counts fsyncs per statement
#   4. crash_probe.py --quick on both arms with JDK 25 and on the head with JDK 21: the control run must pass, the arm identity must hold
# Cores 14,15, nice 19. Expected: about 10 minutes.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
CPUS=${CPUS:-14,15}
need_libs
mkdir -p "$W/db" "$W/tmp" "$W/cwd" "$W/cls"
rm -f "$W/smoke.OK"
S=$HERE/smoke
rm -rf "$S"; mkdir -p "$S"
compile_all
cd "$W/cwd"
for jdk in 25 21; do
  home=$(jhome_of "$jdk"); jflags "$home" "jdk$jdk" 2g
  for arm in head base; do
    lib=$(lib_of "$arm")
    rm -rf "${W:?}/db/"*
    timeout 300 nice -n 19 taskset -c "$CPUS" "$home/bin/java" "${FL[@]}" -cp "$lib/*:$W/cls" DdlFloor \
      --label "$arm-jdk$jdk" --jvm 0 --dir "$W/db" --reps 1 --big 0 --variants perstmt,reopen \
      > "$S/ddl-$arm-jdk$jdk.out" 2> "$S/ddl-$arm-jdk$jdk.err"
    n=$(grep -c '^STMT' "$S/ddl-$arm-jdk$jdk.out" || true)
    [ "$n" -ge 20 ] || { echo "smoke: $arm jdk$jdk gave $n STMT lines, need 20" >&2; exit 1; }
    if grep -q '^ERR' "$S/ddl-$arm-jdk$jdk.out"; then echo "smoke: ERR line in $arm jdk$jdk" >&2; exit 1; fi
  done
done
home=$JDK25; jflags "$home" jdk25 2g
rm -rf "${W:?}/db/"*
timeout 400 nice -n 19 taskset -c "$CPUS" strace -f -y -ttt -e trace=fsync,fdatasync,rename,renameat,renameat2 -o "$S/strace-head-jdk25.txt" \
  "$home/bin/java" "${FL[@]}" -cp "$LIB_head/*:$W/cls" DdlFloor --label head-jdk25 --jvm 0 --dir "$W/db" --reps 1 --mark --big 0 \
  --variants perstmt,reopen > "$S/strace-head-jdk25.out" 2> "$S/strace-head-jdk25.err"
rm -rf "${W:?}/db/"*
for spec in "head 25" "base 25" "head 21"; do
  set -- $spec
  arm=$1; jdk=$2
  "$UV" run --no-project --python 3.12 python -I "$HERE/crash_probe.py" --arm "$arm" --lib "$(lib_of "$arm")" --jhome "$(jhome_of "$jdk")" --jdk "$jdk" \
    --cls "$W/cls" --work "$W/smoke-$arm-jdk$jdk" --out "$S/crash" --cpus "$CPUS" --quick > "$S/crash-$arm-jdk$jdk.log" 2>&1
done
"$UV" run --no-project --python 3.12 python -I "$HERE/summarize.py" smoke "$S"
date -Is > "$W/smoke.OK"
echo "smoke ok"
