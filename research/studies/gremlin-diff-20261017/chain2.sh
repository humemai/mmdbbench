#!/usr/bin/env bash
# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# chain2.sh : final generator, upstream main / JDK25: the four first seeds again (so every run in out/ comes from the same generator) plus seeds 9-12.
cd "$(dirname "$0")"
rm -rf out/main25 out/main25-s1 out/main25-s2 out/main25-s3
./rerun.sh jars-a759246daa 25 main25 4000 20261017 > /dev/null 2>&1
for s in 1 2 3; do ./rerun.sh jars-a759246daa 25 main25-s$s 4000 $s > /dev/null 2>&1; done
for s in 9 10 11 12; do ./rerun.sh jars-a759246daa 25 main25-s$s 5000 $s > /dev/null 2>&1; done
echo CHAIN2-DONE
