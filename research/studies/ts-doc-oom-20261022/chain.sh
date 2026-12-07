#!/usr/bin/env bash
# chain.sh: the whole matrix as ONE quiet_build job (declared 7 GB: each probe container is -m 6g, HEAP 3g = 50%, one at a time).
# 4.86M rows of the ts1000 corpus = the ratio of ts1000's 25.92M rows to the 32g cap (0.81M rows per GiB), at cap 6g.
cd "$(dirname "$0")"; D=$PWD; LIM=${LIM:-4860000}; CAP=${CAP:-6g}; HEAP=${HEAP:-3g}; echo "chain start $(date -Is)" >> logs/chain.log
# manifest of the Oct 8 / Sept rows (engine version strings), from the archive
mkdir -p logs/rows && tar --zstd -xf ../../archive/old-instrument-rows-20261021.tar.zst -C logs/rows --wildcards 'mini/results/raw/l4_arcadedb_ts_doc_ingest_ts1000_r*' 'mini/results/raw/l4_arcadedb_ts_native_ingest_ts1000_r1.json' 2>> logs/chain.log
# synced wheel overlay (pure --target install over the 26.10.1 image; the wheel bundles its JRE)
mkdir -p ov-sync ov-sep; docker run --rm -v "$D/ov-sync:/ov" -v $BUILD_SCRATCH/sync-7f65a6e642:/w:ro --entrypoint pip dbbench:arcadedb install -q --no-deps --target /ov /w/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl >> logs/chain.log 2>&1
SEP=${SEP_VERSION:-26.9.1}; docker run --rm -v "$D/ov-sep:/ov" --entrypoint pip dbbench:arcadedb install -q --no-deps --target /ov "arcadedb-embedded==$SEP" >> logs/chain.log 2>&1
./run_one.sh smoke dbbench:arcadedb-26102 2g 1g 100000 "" --idle-s 3
./run_one.sh r26101 dbbench:arcadedb "$CAP" "$HEAP" "$LIM" ""
./run_one.sh r26102 dbbench:arcadedb-26102 "$CAP" "$HEAP" "$LIM" ""
./run_one.sh rsync dbbench:arcadedb "$CAP" "$HEAP" "$LIM" "$D/ov-sync"
[ -n "$(ls ov-sep 2>/dev/null)" ] && ./run_one.sh rsep dbbench:arcadedb "$CAP" "$HEAP" "$LIM" "$D/ov-sep"
python3 make_table.py logs > logs/timeline.md 2>> logs/chain.log; echo "chain done $(date -Is)" >> logs/chain.log
