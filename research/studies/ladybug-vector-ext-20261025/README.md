# ladybug 0.21.2 cannot LOAD vector (2026-10-25): the #129 re-run on 0.22.0, and the re-pin

Decision (DECISIONS #215), PR humemai/arcadedb-embedded-python#541 (draft). Upstream: LadybugDB/ladybug#1390 (already filed); `ISSUE-DRAFT.md` is a comment for it, not posted. Untimed laptop runs, `quiet_build.sh` (HEAVY_CPUS=8-15, NEED_GB 2 to 10, never cores 6,7), a scratch copy of `benchmarks/experiments` from origin/main `ad5997d140` with the image names sed'ed to throwaway layers over `dbbench:client` / `dbbench:dense` (`Dockerfile.client`, `Dockerfile.c204`; the shared tags were never retagged). Rows in `rows/`, drivers `run_all.sh` / `run_rest.sh`, extension probe `ext_probe.py`.

## The #129 crash on 0.22.0

DECISIONS #129 moved the pin off 0.20.4 because the dense arm's mutation phase crashes after a deleted vector key is re-inserted. Same harness, `ladybug_dense`, micro (5,000 vectors), `BENCH_DENSE_MUTATE=1` (mutation is on at `small` only by default), 1,000 deletes then 1,000 re-inserts:

| ladybug | result |
|---|---|
| 0.20.4 (control) | the process dies at `mutate-insert-start` straight after `mutate-delete-done recall=0.9981 still_returned=0`; no row, no error text (`rows/ctl204-dense-micro.clientlog`). The crash reproduces here. |
| 0.22.0 | completes: recall 0.9987, 0.9963 after the deletes, 0.9997 after the re-inserts, `mutate_deleted_hits` 0 (`rows/lb22-dense-micro.jsonl`) |
| 0.22.0, small (1M vectors, the stage's own mutation pass) | completes in 677.6 s: index 111.58 s, recall 0.9763, 0.978 after the deletes (0 deleted hits), 0.9779 after the re-inserts, re-insert pass 56.6 s (`rows/lb22-dense-small.jsonl`) |

The crash is gone on 0.22.0. Other lane cells on 0.22.0: l2 micro `ladybug_graph` oltp and olap ok, all 15 `res_*_digest` equal to a 0.21.2 run on the same tree (`rows/lb22-graph-micro.jsonl`, `rows/lb21-graph-micro.jsonl`); e2 `ladybug_e2` (recall_retrieval 0.775 at ef 100, the pre-#516 breadth of this tree) and `composed_embedded_sqlite_lance_ladybug` (0.7515) ok (`rows/lb22-e2.jsonl`). Not run: `ladybug_lifecycle` (not in any qC stage).

## Facts about the extension

- v0.21.0 vector file: Last-Modified Sun, 25 Oct 2026 04:28:49 GMT, 1164248 bytes, sha256 `ffb7451bb0347a27f0188ac2a99fb180c1880b9202ff9dfcd9b6e1db8cbec87e`. v0.22.0: 04:29:24 GMT, 1164248 bytes, sha256 `23da57e805fed208f1eacb4b011cb0c2e917ae098fa6853763e44221211e71b0` (the pin in `build_images.sh`). `v0.21.1` and `v0.21.2` paths: 404. PyPI: 0.21.2 uploaded 2026-10-01 22:25 UTC, 0.22.0 on 2026-10-25 04:45:04 UTC.
- `INSTALL vector` on a file already present is a no-op: sha256 and mtime unchanged after a second INSTALL, with the network on and with `--network none` (`ext_probe.py` on a committed container). So a build-time bake pins the file for every cell with no lane change.
- The client image built from the PR tree (`build_images.sh client` under a throwaway tag, 45 s) bakes the extension; `INSTALL vector; LOAD vector` works with the network off.
- DuckDB: `INSTALL vss` and `INSTALL duckpgq FROM community` run in the cell (e2_hybrid, l3d_dense, l2_graph, l5_*); the extension version is recorded on the row. Same overwrite risk; baking them is the open follow-up (COMPARATORS.md "Runtime extensions").
- Upstream context (read 2026-10-25): #1390 diagnosis (run 38963529396 on `sync_submodule2` wrote `releases/v0.21.0`), #1010 (stale binaries, Cloudflare 180-day cache), #903, #1000 (adsharma against a LOAD fallback dir).

## Mini after the merge

Stages `git pull --ff-only` and run `build_images.sh client composed dense duckdb mongo-search pg-age` at start (qC02.sh lines 41 and 205), so nothing is installed by hand; see the PR.
