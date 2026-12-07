#!/usr/bin/env bash
# extra.sh: reruns of the two configs the harness itself broke, plus the feature and churn runs
cd "$(dirname "$0")"; O=out/extra-main-jdk25.txt; : > "$O"
run() { echo "=== $*" >> "$O"; timeout 1800 ./run.sh "$@" >> "$O" 2>&1; }
run src/VecHunt.java main 25 COSINE 8 20000 100 mut=true
run src/VecHunt.java main 25 COSINE 64 20000 100 mut=true
run src/VecHunt.java main 25 COSINE 64 2000 100 mut=true k=500 compact=false
run src/VecFeat.java main 25 EUCLIDEAN 64 10000 30
run src/VecFeat.java main 25 DOT_PRODUCT 64 10000 30
run src/VecFeat.java main 25 COSINE 64 10000 30 buckets=4
run src/VecHunt.java main 25 EUCLIDEAN 64 30000 20 mbr=2000 churn=40 batch=500
run src/VecHunt.java main 25 COSINE 64 30000 20 mbr=2000 churn=40 batch=500 quant=INT8
run src/VecHunt.java main 25 DOT_PRODUCT 32 20000 20 churn=30 batch=400 buckets=3
echo "=== DONE" >> "$O"
