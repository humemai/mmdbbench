#!/usr/bin/env bash
# phase 6b: the image with jvector's Highway provider forced (ARCADEDB_VECTOR_PROVIDER=native); the first phase 6 runs left it unset and got the scalar provider.
cd "$(dirname "$0")"
B=$HOME/build-scratch/native-lib
export REPRO_CP="$PWD/vapi-repro/meta:$(cat ~/build-scratch/native-ffm-probe/cp.txt)"
rm -f $B/p6/vapi/svm_err*
$HOME/build-scratch/wt-native-spike/native-spike/scripts/phase6-repro.sh JvAll > vapi-repro/logs/build-JvAll-meta-final.out 2>&1
cp $B/p6/vapi/svm_err*.md vapi-repro/logs/svm_err-JvAll-meta.md; cp $B/p6/vapi/build-JvAll.log vapi-repro/logs/build-JvAll-meta-final.log
unset REPRO_CP
L=$B/p5/p6samp/libarcadedb.so
./vc6.sh image-native-a native $L ARCADEDB_VECTOR_PROVIDER=native
./vc6.sh jpype-c jpype -
./vc6.sh image-native-b native $L ARCADEDB_VECTOR_PROVIDER=native
./vc6.sh image-native-sample native $L ARCADEDB_VECTOR_PROVIDER=native ARCADEDB_NATIVE_SAMPLE=20
echo RUN6B_DONE
