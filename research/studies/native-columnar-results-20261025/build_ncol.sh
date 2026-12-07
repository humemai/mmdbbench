#!/usr/bin/env bash
# the one image build of this study: native-preview + #520 + #521 + this PR (clean tree, no instrumentation). Through quiet_build:
#   XMX=8g HEAVY_CPUS=8-15 NEED_GB=10 JOB_MEM_GB=11 bash ../../tools/quiet_build.sh bash build_ncol.sh
O=$HOME/build-scratch/native-lib/ncol; mkdir -p "$O"; rm -f "$O/exit.code"
cd "$HOME/build-scratch/wt-ncolres" && XMX=${XMX:-12g} bash native-spike/scripts/preview-build.sh "$O" > "$O/qb.out" 2>&1; echo $? > "$O/exit.code"
