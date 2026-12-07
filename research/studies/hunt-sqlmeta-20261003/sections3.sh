#!/usr/bin/env bash
until grep -q "done nz fresh" out/sections2.log; do sleep 15; done
./run.sh SqlMeta.java cecb 25 run 1 1600 threads=4 section=unicode > out/unicode-cecb-25-1-1600.txt 2>&1; echo "done unicode"
./run.sh SqlMeta.java cecb 25 run 1 1600 threads=4 section=special > out/special-cecb-25-1-1600.txt 2>&1; echo "done special"
