#!/usr/bin/env bash
./run.sh SqlMeta.java cecb 25 run 1 1600 threads=4 section=xtype-noin > out/xtype-noin-cecb-25-1-1600.txt 2>&1; echo "done xtype-noin"
./run.sh SqlMeta.java cecb 25 run 1601 6000 threads=4 section=main > out/main-cecb-25-1601-6000.txt 2>&1; echo "done main 1601-6000"
./run.sh SqlMeta.java cecb 25 run 1 320 threads=4 section=nz fresh=1 > out/nz-fresh-cecb-25-1-320.txt 2>&1; echo "done nz fresh"
