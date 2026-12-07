#!/usr/bin/env bash
until grep -q "done special" out/sections3.log; do sleep 15; done
./run.sh SqlMeta.java cecb 21 run 1 1600 threads=4 section=main > out/main-cecb-21-1-1600.txt 2>&1; echo "done main jdk21"
./run.sh SqlMeta.java cecb 25 export 1 600 /p/export-1-600.jsonl threads=4 layouts=base,lsmI,compS,uniq,mbIdx > out/export-cecb-25-1-600.txt 2>&1; echo "done export"
