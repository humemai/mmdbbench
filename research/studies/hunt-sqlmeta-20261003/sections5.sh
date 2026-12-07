#!/usr/bin/env bash
until grep -q "done export" out/sections4.log; do sleep 15; done
./run.sh SqlMeta.java cecb 25 run 1 1600 threads=4 section=unicode > out/unicode2-cecb-25-1-1600.txt 2>&1; echo "done unicode2"
