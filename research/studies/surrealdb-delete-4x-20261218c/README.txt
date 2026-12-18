REMOVE WHEN: the 4.1.0 result is posted on humemai/arcadedb-embedded-python#483 and on the SurrealDB page of the benchmark (humemai/mmdbbench#796).

surrealdb-delete-4x-20261218c: the SurrealDB delete study of humemai/arcadedb-embedded-python#483 on the pinned server of the next pass (v4.1.0), with v3.2.6 (the pin of the 26.12.1 pass) as the control.

The question: after `BEGIN; DELETE $n<->knows; DELETE $n; COMMIT;` over the 1,000 persons that the cell created, does a scan still find one person and its edge? On v3.3.4 it did in 6 of 12 runs (0 of 12 on v3.2.4), with no error and delete_ops 1000 every time, and only after the cell had served a read workload first (surrealdb/surrealdb#7627). A clean run has delete_n 0 and edges_n 0.

What runs: the real l2 graph OLTP cell of the benchmark (runner.py of the harness checkout at HARNESS_SHA, `--lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 --mem 4g --tier sweep --workers 1`; the publishing tier asks for timing settings that a correctness run does not need), one cell per run, a fresh server container and a fresh client container every run, the two versions alternating with the control first. lane_wrap.py swaps only the server image and the client image; nothing in the checkout is edited. The cell takes about 430 s (3.3.4 study). Untimed: correctness, not timing.
  v3.2.6  surrealdb/surrealdb@sha256:516880cf27ee605f026cbd4f9381d154bc6d7c46a7d1d128205c9686ef234ff3  (the control; RocksDB storage)
  v4.1.0  surrealdb/surrealdb@sha256:22a0c49a4bdd77205f086cb824a39d18300186228e9e5c332a5023c0e11a0a53  (the server of #796; SurrealKV storage. The cell's path `rocksdb:/tmp/surreal/db?sync=never` is the same text for both: 4.x accepts the old scheme as a deprecated alias and opens SurrealKV)
Both servers run the same command line and the same cell; the two differ by version and by storage engine, which is what the pass runs.

Phases (one claim each; never started by hand on a lane host)
  smoke   2 cells (one per version), about 15 minutes: checks the harness checkout, both images, the client image and the row reader. Never a result.
  study   RUNS (12) runs per version, 24 cells, about 3 hours.
Results: results/$OUT/lane-results.txt (one LANE line per run, then LANE-SUMMARY per version), results/$OUT/env.txt, run.log (last line `FINAL PASS $OUT` or `FINAL FAIL $OUT rc=N`). A run that left a row behind is a finding and the kit still passes; FINAL FAIL means a step failed or three runs in a row gave no row.

Tower claim (queue the smoke first, then the study; both untimed, no cell_class)
  queue_add study=surrealdb-delete-4x-20261218c out=smoke memory_gb=8 cpus=4 est_hours=0.4 issue=humemai/mmdbbench#796
  queue_add study=surrealdb-delete-4x-20261218c out=study memory_gb=8 cpus=4 est_hours=3.2 issue=humemai/mmdbbench#796 after=surrealdb-delete-4x-20261218c@smoke
  cpu 4: both containers of a cell are confined to HUMEM_HOST_CPUS (the 3.3.4 study used four cpus, 8-11). memory 8 GB: the server container is capped at 4 GB (swap off), the client container and the docker daemon sit beside it (the 3.3.4 study reserved 8). Hours: 24 cells x 430 s = 2.9 h, plus the first pull of two images and the checkout: 3.2 h.

Before the claim: set HARNESS_SHA in config.env to the merge commit of the PR of #796 (the commit that carries the v4.1.0 pin and the sync-mode read-back of 4.x), then seal: `sha256sum config.env lane_wrap.py check_row.py run_ab.sh README.txt > SHA256SUMS` (run_ab.sh refuses a changed file). The host needs docker; run_ab.sh builds its own client image with the 3.0.0 SDK (config.env) and pulls the two server images on the first run.
