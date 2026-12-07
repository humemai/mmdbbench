REMOVE WHEN: the dataset is public under the humemai organization on Hugging Face and the owner's session has verified it (humemai/mmdbbench#337). Private notes tree: never pushed, never copied to a public repo. The token is never written down.

hf-openalex-20261204: publish the OpenAlex subsets (small 1,000,000 works, large = the whole pool, 4,197,423 works) as a dataset on Hugging Face, from the mini.

Why the mini: the laptop to mini link (267 ms) gave about 1 MB/s, the mini's own internet 68 MB/s down and 6.6 MB/s up (owner's measurement, 2026-12-05). The owner allowed the mini's own Hugging Face token (~/.cache/huggingface/token, read only by huggingface_hub inside the job, never printed, never copied off the mini).
Target: PRIVATE dataset repo HF_REPO (config.env), made beforehand. The kit never makes it public and never transfers it: the owner's session does that, after verifying.

Input (the finished outputs, only read; the stage is hard links, so no 7.7 GB copy): POOL_ROOT = openalex-sample-20261202/results/main (pool/*.jsonl.gz, pool.sha256, pool_summary.json) and SMALL_ROOT = openalex-small-20261204/results/main (small/, ids_small.txt.gz, ids_large.txt.gz, small_ids.tsv.gz, pool_ids.tsv.gz, ids.sha256, sizes_manifest.json, small_result.json). The sha256 of the recorded sums files is pinned in config.env and checked first.

Run (Worker, never by hand): `bash ./run_ab.sh` with OUT set (smoke, upload; smoke2, upload2 ... are reruns under a fresh label). First `sha256sum -c SHA256SUMS`. Lane check HUMEM_HOST_LANE=bulk and Cpus_allowed_list = HUMEM_HOST_CPUS (a laptop test: HF_LOCAL=1).
  OUT=smoke   stage, all checks, SHA256SUMS, the card. No token read, nothing uploaded.
  OUT=upload  token check (fails in seconds unless the mini's token can write to HF_REPO and the repo is private), the same checks and card, upload_large_folder (resumable: a rerun of OUT=upload continues from results/upload/stage/.cache), verify_remote.
Exit: 0 PASS, 2 usage or SHA256SUMS differ or not the bulk lane, 4 a precondition, check, token or verification failed, 5 not confined to the lane's cpus. The last line of results/$OUT/run.log and of stdout is `FINAL PASS ...` or `FINAL FAIL ...`.

Tower claims (queue them; no cell_class, never by hand).
  smoke:  queue_add study=hf-openalex-20261204 out=smoke host=mini lane=bulk memory_gb=4 issue=humemai/mmdbbench#337 note="stage checks and card of the OpenAlex dataset"
  upload: queue_add study=hf-openalex-20261204 out=upload host=mini lane=bulk memory_gb=4 issue=humemai/mmdbbench#337 note="upload of the OpenAlex dataset to the private HF repo" after=hf-openalex-20261204@smoke
Time (estimates): smoke 10 to 20 minutes (reads 7.7 GB gzip once, 5.2M lines parsed and hashed on 4 workers, then the cross checks), plan 30. upload: the same checks, then 7.7 GB at about 6.6 MB/s up = about 20 minutes plus the hashing by huggingface_hub, plan 60 to 90.
Memory: 4 GB declared. Basis: the main process keeps the 4.2M ids and ranks (about 0.4 GB of strings, an id to index dict, two sets of ranks and ids, the sorted order: about 2 GB at most), workers hold one file each; prep.py prints the peak RSS into results/$OUT/prep.log. Disk: hard links, so only the upload cache and the logs; the kit refuses with under MIN_FREE_GB free. nice 10.

Checks (one failed check is FINAL FAIL, exit 4; prep.py)
  every small file: sha256, bytes, works and JSON bytes (per file WITHOUT the newline, as sizes_manifest.json counts them) equal sizes_manifest.json; every large file: sha256 equals pool.sha256; every line starts with a work id; works and JSON bytes equal pool_summary and the run record
  the rank is recomputed from every id (SHA-256(seed|id)[:8]): ids and ranks unique, all below the pool threshold floor(4,200,000 * 2^64 / snapshot records), the 1,000,000th lowest rank equals the recorded cut-off and the next is higher, the highest rank equals the recorded one
  small = exactly the 1,000,000 lowest-rank works of large (id set equal); every small line equals the same work's line in large (hash of the line bytes) with the same rank
  the id files: sha256 against ids.sha256 and the run record, ids_small/ids_large list exactly the ids in small/ and large/ sorted as strings, small_ids.tsv.gz and pool_ids.tsv.gz equal the recomputed (id, rank, part)
  verify_remote: every remote file present with the local size, the LFS sha256 of every file equals SHA256SUMS, ids/ids_small.txt.gz, SHA256SUMS and README.md downloaded and equal to the stage files

Outputs (results/$OUT)
  stage/small, stage/large, stage/ids (hard links), stage/SHA256SUMS (sha256sum format, relative paths), stage/README.md (the dataset card: every number from stats.json by card.py), stats.json, pins.sha256, env.txt, token.log (upload), prep.log, card.log, upload.log, verify_remote.log, remote_files.tsv (path, size, LFS sha256), dl/ (the downloaded files), run.log
Layout published: small/ (10 files), large/ (1,898 files, the pool's .jsonl.gz only, not the per-part .json), ids/ (4 files), SHA256SUMS, README.md. No transitional wording in the card.
