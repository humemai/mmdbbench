#!/usr/bin/env bash
# JVM gate -> compile gate -> image build (one, XMX=8g) -> tests + digests + before/after probe -> out/tables.md. Markers CHAIN4_DONE, CHAIN4_FAILED.
# Build exit code: ~/build-scratch/native-lib/ncol/exit.code. Every heavy step goes through quiet_build (HEAVY_CPUS=8-15).
cd "$(dirname "$0")"; mkdir -p out; G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1; Q=../../tools/quiet_build.sh; fail() { touch CHAIN4_FAILED CHAIN4_DONE; exit 1; }
rm -f CHAIN4_FAILED CHAIN4_DONE RUN_DONE
HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=4 bash $Q bash jvm_gate.sh > out/jvm_gate.log 2>&1 || fail
grep -q "mismatches: 0" out/jvm_gate.log || fail
( cd $HOME/build-scratch/wt-ncolres && HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=4 JAVA_HOME=$G bash $OLDPWD/$Q ./mvnw -B -q --no-transfer-progress -f native-spike/pom.xml -DskipTests -Darcadedb.version=26.10.2 -Dgraalvm.version=25.4.4.1.1 compile ) > out/compile.log 2>&1 || fail
XMX=8g HEAVY_CPUS=8-15 NEED_GB=10 JOB_MEM_GB=11 bash $Q bash build_ncol.sh > out/build_wrapper.log 2>&1
[ "$(cat $HOME/build-scratch/native-lib/ncol/exit.code 2>/dev/null)" = 0 ] || fail
HEAVY_CPUS=8-15 NEED_GB=5 JOB_MEM_GB=7 bash $Q bash run_ncol.sh > out/run_wrapper.log 2>&1
python3 make_table.py > out/tables.md 2> out/tables.err
touch CHAIN4_DONE
