#!/usr/bin/env bash
# python prep -> compile gate -> image build (one, XMX=8g) -> before/after arms + digests -> out/tables.md. Markers CHAIN3_DONE, CHAIN3_FAILED.
cd "$(dirname "$0")"; G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1; Q=../../tools/quiet_build.sh
bash prep_python.sh > out/prep.log 2>&1 || { touch CHAIN3_FAILED CHAIN3_DONE; exit 1; }
( cd $HOME/build-scratch/wt-nnext && HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=4 JAVA_HOME=$G bash $OLDPWD/$Q ./mvnw -B -q --no-transfer-progress -f native-spike/pom.xml -DskipTests -Darcadedb.version=26.10.2 -Dgraalvm.version=25.4.4.1.1 compile ) > out/compile.log 2>&1 || { touch CHAIN3_FAILED CHAIN3_DONE; exit 1; }
XMX=8g HEAVY_CPUS=8-15 NEED_GB=10 JOB_MEM_GB=11 bash $Q bash build_nnext.sh > out/build_wrapper.log 2>&1
[ "$(cat $HOME/build-scratch/native-lib/nnext/exit.code 2>/dev/null)" = 0 ] || { touch CHAIN3_FAILED CHAIN3_DONE; exit 1; }
HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=5 bash $Q bash run_nr1.sh > out/run_wrapper.log 2>&1
python3 make_table.py > out/tables.md 2> out/tables.err
touch CHAIN3_DONE
