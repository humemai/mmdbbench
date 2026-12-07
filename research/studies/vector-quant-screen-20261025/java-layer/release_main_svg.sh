#!/usr/bin/env bash
# release_main_svg.sh: remove the skip marker of the main-svg timed queue line (OUT=main-svg-sift128-100k) once the untimed prep of the storeVectorsInGraph arm (main-svg-prep-<sha10>-sift128-100000.OK) AND the dry run of its timed script
# (main-svg-dry-<sha10>.OK) ended OK. Called by prep_main_svg_cell.sh and dry_main_svg.sh. Pattern of release_main.sh.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip; S=${L1MAIN:-f8ae3a8e7f}; M=$SK/vector-quant-screen-20261025_java-layer@main-svg-sift128-100k
if [ -e "$H/main-svg-prep-$S-sift128-100000.OK" ] && [ -e "$H/main-svg-dry-$S.OK" ]; then [ -e "$M" ] && rm -f "$M" && echo "$(date -Is) released queue line main-svg-sift128-100k"; fi
exit 0
