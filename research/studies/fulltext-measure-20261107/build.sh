#!/usr/bin/env bash
# REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT RUN. Dev loop compile, run by the queue line ftm-test (never by hand in a session shell).
# Compile src/*.java with JDK 25 into $BASE/classes25 (the build that counts); then, as a step that cannot fail the build, with JDK 21 into $BASE/classes21. Usage: build.sh [25|21]
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
CP=$(cp_of)
compile() { # compile VERSION
  local v=$1 d out; d=$(jdkdir "$v"); out=$BASE/classes$v
  [ -x "$d/bin/javac" ] || { echo "no javac in $d (the exact-scan-micro-20261106 prep extracts the JDKs)" >&2; return 1; }
  rm -rf "$out"; mkdir -p "$out"
  local files=("$H"/src/*.java)
  timeout 600 "$d/bin/javac" -J-Xmx1g -Xlint:-options -encoding UTF-8 -cp "$CP" -d "$out" "${files[@]}"
  echo "compiled ${#files[@]} files with jdk$v into $out"
}
if [ $# -ge 1 ]; then compile "$1"; exit $?; fi
compile 25
set +e
if compile 21 2>&1; then echo "JDK21 compile check: OK"; else echo "JDK21 compile check: FAILED (does not fail the main build)"; fi
exit 0
