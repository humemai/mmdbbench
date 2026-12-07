#!/usr/bin/env bash
# Smallest-scale smoke of the verification of ArcadeData/arcadedb PR 11540, and the first compile of the Java sources (the laptop guard keeps javac out of a session shell). On success it
# writes $W/smoke.OK, which run.sh insists on. What it does (the same code as the real run, MODE=smoke of run.sh, into smoke/):
#   1. compile the cell harness and the settings probe against the base jars, StreamDiff against the head jars
#   2. per JDK (25, 21): the settings probe on the base and the head, the stream differential (about 420 small files, every reader), an edge stream of 64 MiB, and a cell at N = 2,000
#      (a base JVM and a head JVM, one timed run per arm, the engine's importer, every reader on the kept files)
#   3. summarize.py smoke: every raw file is present and complete and the controls hold (the verdict it prints is NOT used here)
# Cores CPUS (default 12-15), nice 19. ESTIMATE (not measured): 4 to 8 minutes.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
need_libs
(cd "$HERE" && sha256sum -c --quiet SHA256SUMS) || die "SHA256SUMS does not match"
mkdir -p "$W/tmp"
rm -f "$W/smoke.OK"
rm -rf "${W:?}/units/smoke" "$HERE/smoke"
compile_all
"$UV" run --no-project --python 3.12 python -I "$HERE/summarize.py" selftest
MODE=smoke bash "$HERE/run.sh" all
date -Is > "$W/smoke.OK"
echo "smoke ok"
