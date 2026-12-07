#!/usr/bin/env bash
# make_semeru_wheel.sh : build the Semeru-JRE copy of the published 26.10.2 JVM wheel. Everything lives in ~/build-scratch/openj9 (never /tmp).
# 1. Semeru open JDK 25.0.4.15 tarball downloaded from ibmruntimes/semeru25-binaries (sha256 checked against the release's .sha256.txt: 56c26f13...8be8433)
# 2. jlink with the module list of the wheel's own jre/release file, plus --strip-debug --compress=zip-6 (the wheel's JRE is 64M; same flags class)
# 3. jlink's output lacks lib/default/libj9shr29.so (the shared class cache library; -Xshareclasses then fails with JVMJ9VM011W/004E): copied from the JDK
# 4. jre/ in an unzipped copy of the published wheel replaced; rezipped (zip -X -y keeps modes)
set -eu; OJ=$HOME/build-scratch/openj9; J=$OJ/jdk/jdk-25.0.4.15
M=$(sed -n 's/^MODULES="\(.*\)"/\1/p' $OJ/wheel-orig/arcadedb_embedded/jre/release | tr ' ' ',')
rm -rf $OJ/jre-semeru; $J/bin/jlink --add-modules "$M" --output $OJ/jre-semeru --no-header-files --no-man-pages --strip-debug --compress=zip-6
cp -p $J/lib/default/libj9shr29.so $OJ/jre-semeru/lib/default/; cp -p $J/lib/J9TraceFormat.dat $J/lib/OMRTraceFormat.dat $OJ/jre-semeru/lib/
rm -rf $OJ/wheel-semeru; cp -a $OJ/wheel-orig $OJ/wheel-semeru; rm -rf $OJ/wheel-semeru/arcadedb_embedded/jre; cp -a $OJ/jre-semeru $OJ/wheel-semeru/arcadedb_embedded/jre
mkdir -p $OJ/wheels; rm -f $OJ/wheels/*.whl; (cd $OJ/wheel-semeru && zip -q -r -X -y $OJ/wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl .)
ls -l $OJ/wheels
