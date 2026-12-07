#!/usr/bin/env bash
# the one image build of this change: native-preview + #535 + the P-04 (db.batch()) and P-01b (insert_parallel vertex rule) glue fixes, clean tree.
# Through quiet_build (chain.sh does it): XMX=8g HEAVY_CPUS=8-15 NEED_GB=10 JOB_MEM_GB=11 bash ../../tools/quiet_build.sh bash build_nbatch.sh
O=$HOME/build-scratch/native-lib/nbatch; mkdir -p "$O"; rm -f "$O/exit.code"
cd "$HOME/build-scratch/wt-nbatch" && XMX=${XMX:-8g} bash native-spike/scripts/preview-build.sh "$O" > "$O/qb.out" 2>&1; echo $? > "$O/exit.code"
