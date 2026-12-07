<!-- REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped. -->
# Laptop full run of the dense-tail A/B (2026-10-22)

Command (from this folder; the script also runs on mini unchanged when LAPTOP is unset):
`LAPTOP=1 nohup setsid bash dense_tail_ab.sh > laptop-run.log 2>&1 &` (PID in `laptop-pid.txt`; end marker `laptop-ALLDONE`, and `ALLDONE` in the out folder).

Arms (Latin square, round 0 dropped by ab.py): `old`, `new`, `new10` (`-Darcadedb.freePageRAM=10`), `new2` (`=2`); all `-Darcadedb.maxPageRAM=640`, heap 4g in a 6g container, SIFT1M 128-d, the lane's DDL. Rounds: 12 after the warm-up, then +1 until 10 clean pairs per figure, at most 22.

Laptop settings: cores 6,7 (prep builds too), `--noise ~/build-scratch/laptop_noise.jsonl`, `tools/quiet_gate.py` before each run (waits while `~/build-scratch/.laptop-quiet` exists), thermal gate 65 C on `thermal_zone7` (x86_pkg_temp, 300 s cap).

Jars (copied once into `~/build-scratch/dense-tail-laptop/jars-{old,new}/lib`; engine `buildNumber` read from `com/arcadedb/arcadedb.properties`):
- old: `~/build-scratch/jars-e5040d0339/arcadedb-lib`, arcadedb-engine 26.10.2, buildNumber e5040d03399113b4f12081692f556160a7a9f696.
- new: `$BUILD_SCRATCH/sync-7f65a6e642/src/package/target/arcadedb-26.11.1-SNAPSHOT-base.dir/arcadedb-26.11.1-SNAPSHOT/lib` (75 jars), arcadedb-engine 26.11.1-SNAPSHOT, buildNumber 7f65a6e64240daaea1969640a23fdf32c9a0a9c1.

Data: `~/bench-data/dense1m` (`sift_train.npy`, `sift_test.npy`). Work and results: `~/build-scratch/dense-tail-laptop` (`out/` holds the per-run `.txt`/`.meta`, `verdicts.txt` at the end).
