#!/usr/bin/env bash
# build-main-svg-layer.sh: compile java-layer for the storeVectorsInGraph arm (README "storeVectorsInGraph arm"): build-main-layer.sh with L1SVG=1, i.e. the same javac / jars / JMH annotation processor of the main variant (L1MAIN, default f8ae3a8e7f),
# but into target-main-<sha10>-svg/classes and MANIFEST-main-<sha10>-svg.txt, so the finished main tree (target-main-<sha10>/, MANIFEST-main-<sha10>.txt) is never rewritten. Through quiet_build (a MEASURE-QUEUE line, MEASURE 0):
#   NEED_GB=3 JOB_MEM_GB=4 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/build-main-svg-layer.sh
# REMOVE WHEN: the main-svg timed line is DONE in ../../../DECISIONS.md.
set -euo pipefail; export L1MAIN=${L1MAIN:-f8ae3a8e7f} L1SVG=1
exec bash "$(cd "$(dirname "$0")" && pwd)/build-main-layer.sh"
